"""
Proves that the assistant works without internet, and checks the main fixes.

    python tests/test_offline.py

On Linux it restarts itself inside a network namespace that has no connection at all,
so not even a library can go online. Takes about a minute.
"""

import io
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT, "app"))


def internet_reachable() -> bool:
    for host in ("1.1.1.1", "9.9.9.9"):
        try:
            socket.create_connection((host, 443), timeout=2).close()
            return True
        except OSError:
            pass
    return False


if __name__ == "__main__" and "--no-network" not in sys.argv and shutil.which("unshare"):
    os.execvp("unshare", ["unshare", "-rn", sys.executable, os.path.abspath(__file__), "--no-network"])


class OfflineTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if internet_reachable():
            raise unittest.SkipTest("Internet is still reachable: disconnect first, this test would prove nothing.")
        from fastapi.testclient import TestClient
        import knowledge_base
        import assistant
        import server
        assistant.log_interaction = lambda *args, **kwargs: None  # keep test questions out of chat_log.jsonl
        cls.kb, cls.assistant = knowledge_base, assistant
        cls.client = TestClient(server.app, base_url="http://127.0.0.1:8000")

    def ask(self, question, max_tokens=40):
        reply = self.client.post("/chat", json={
            "messages": [{"role": "user", "content": question}], "max_tokens": max_tokens})
        self.assertEqual(reply.status_code, 200)
        return reply.text

    def test_answers_from_documents(self):
        reply = self.ask("How do I scan for open ports with nmap?")
        self.assertIn("From your documents", reply)
        self.assertIn('"text"', reply)

    def test_sources_can_be_opened(self):
        with mock.patch("llm_backend.stream_generate", return_value=iter(["ok"])):
            reply = self.ask("what did the morris worm do")
        sources = json.loads(reply.split("\n\n")[0].removeprefix("data: "))["sources"]
        self.assertEqual(sources[0]["name"], "hacking_history.md")
        self.assertIn("Morris", sources[0]["text"])
        full = self.client.get("/source", params={"name": "hacking_history.md"}).json()["text"]
        self.assertIn(sources[0]["text"], full)
        for name in ("missing.md", "../../etc/passwd", "ls manual"):
            self.assertEqual(self.client.get("/source", params={"name": name}).status_code, 404, name)

    def test_document_manager(self):
        name = "test & notes #1.md"
        self.addCleanup(self.kb.delete_document, name)
        before = self.client.get("/documents").json()
        self.assertNotIn(name, before)
        self.client.post("/upload", files={"file": (name, b"# Zebracrawl\nzebracrawl maps lab networks.")})
        self.assertEqual(self.client.get("/documents").json(), {**before, name: 1})
        self.assertEqual(self.kb.query_knowledge("what is zebracrawl")[1], [name])
        delete = lambda **headers: self.client.delete("/documents", params={"name": name}, headers=headers).status_code
        self.assertEqual(delete(Origin="https://evil.example"), 403)
        self.assertEqual(delete(), 200)
        self.assertEqual(delete(), 404)
        self.assertEqual(self.client.get("/documents").json(), before)
        self.assertEqual(self.kb.query_knowledge("what is zebracrawl")[1], [])

    def test_answers_without_documents(self):
        reply = self.ask("who won the cricket match today")
        self.assertIn("General knowledge", reply)
        self.assertIn('"text"', reply)

    def test_search_finds_the_right_document(self):
        for question, source in [("bloodhound", "kali_linux.md"), ("how do I crack a wifi password", "kali_linux.md"),
                                 ("wannacry kya tha", "hacking_history.md"), ("what is SSRF", "A10_2021")]:
            self.assertIn(source, " ".join(self.kb.query_knowledge(question)[1]), question)
        for question in ("best recipe for biryani", "i see", "explain more"):
            self.assertEqual(self.kb.query_knowledge(question)[1], [], question)

    def test_commands_keep_their_line_breaks(self):
        chunks = self.kb.chunk_text("# Scan\nRun this:\n```\nnmap -sV 10.0.0.5\nnmap -p- 10.0.0.5\n```\n# Next\nText")
        self.assertEqual(chunks, ["# Scan\nRun this:\n```\nnmap -sV 10.0.0.5\nnmap -p- 10.0.0.5\n```", "# Next\nText"])

    def test_small_talk_is_not_confused_with_questions(self):
        self.assertTrue(self.assistant.is_conversational_chitchat("hi bro"))
        self.assertFalse(self.assistant.is_conversational_chitchat("what is phishing"))

    def test_pasted_output_is_recognised_and_split(self):
        split = self.assistant.split_pasted_output
        scan = "\n".join(f"{port}/tcp open" for port in range(20, 30))
        self.assertEqual(split("what is nmap?"), ("what is nmap?", ""))
        self.assertEqual(split(f"explain this\n```\n22/tcp open\n```"), ("explain this", "22/tcp open"))
        self.assertEqual(split(f"is this safe?\n\n{scan}"), ("is this safe?", scan))
        self.assertEqual(split(scan), ("Explain this output.", scan))
        self.assertEqual(self.assistant.condense("\x1b[31mred\x1b[0m\n\n\nsame\nsame\n"), ["red", "same"])
        lines = [f"line {n} " + "x" * 50 for n in range(400)]
        parts = self.assistant.split_into_parts(lines, 1000)
        self.assertGreater(len(parts), 3)
        self.assertEqual("\n".join(parts).splitlines(), lines)

    def test_terminal_version_explains_piped_output(self):
        import nullsage
        piped = mock.Mock(isatty=lambda: False, buffer=io.BytesIO(b"22/tcp open ssh OpenSSH 7.2p2\n80/tcp open http"))
        shown = io.StringIO()
        with mock.patch("sys.stdin", piped), redirect_stdout(shown), \
                mock.patch.object(self.assistant, "SYSTEM_PROMPT", "Answer in one short sentence."):
            self.assertEqual(nullsage.main(["explain", "this"]), 0)
        self.assertIn("Based on the output you gave", shown.getvalue())
        self.assertGreater(len(shown.getvalue()), 100)

    def test_terminal_version_works_from_any_folder(self):
        with tempfile.TemporaryDirectory() as folder:
            run = lambda *args: subprocess.run([sys.executable, "-B", os.path.join(ROOT, "app", "nullsage.py"), *args], cwd=folder,
                                               stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=60).stdout
            self.assertIn("hacking_history.md", run("--list"))
            self.assertIn("nmap -sn", run("/nmap"))
            self.assertIn("Did you mean /hydra", run("/hidra"))
            self.assertEqual(os.listdir(folder), [])

    def test_skills(self):
        import skills
        self.assertEqual(skills.split_command("/burp what is Repeater?"), ("burpsuite", "what is Repeater?"))
        self.assertEqual(skills.split_command("/etc/passwd is what?"), ("", "/etc/passwd is what?"))
        self.assertIn("Send a file", skills.look_up("netcat", "transfer a file"))
        with mock.patch("llm_backend.stream_generate", side_effect=AssertionError("the model is not needed")):
            self.assertIn("nmap -sn", self.ask("/nmap"))
            self.assertIn("/sqlmap", self.ask("/skills"))
        with mock.patch("llm_backend.stream_generate", return_value=iter(["ok"])) as model:
            self.assertIn("nmap skill", self.ask("/nmap the host blocks ping"))
        self.assertIn("nmap -Pn", model.call_args[0][0][-1]["content"])
        self.assertIn("nmap -sn", self.client.get("/source", params={"name": "nmap skill"}).json()["text"])

    def test_skills_use_real_options(self):
        import manuals
        import skills
        for skill in skills.all_skills().values():
            with self.subTest(skill.name):
                self.assertTrue(skill.description)
                self.assertEqual(manuals.unknown_flags(skill.text), {})

    def test_terminal_look(self):
        import terminal
        formatter = terminal.Formatter()
        shown = [formatter.line(line)[0] for line in ("```bash", "nmap -p- a \\", "  -oN `b`", "```", "Use **-p-**")]
        self.assertEqual([t.plain for t in shown if t], ["  nmap -p- a \\", "    -oN `b`", "Use -p-"])
        self.assertNotIn("\x1b", terminal.printable("\x1b]0;title\x07\x1b[2Jtext"))

    @unittest.skipUnless(shutil.which("man") and shutil.which("nmap"), "needs nmap and its manual")
    def test_manuals(self):
        import manuals
        text, sources = manuals.look_up("how do I scan all ports with nmap")
        self.assertEqual(sources, ["nmap manual"])
        self.assertIn("-p <port ranges>", text)
        self.assertEqual(manuals.look_up("what is phishing"), ("", []))
        good = "```bash\nsudo nmap -sCV -p- -T4 --min-rate 1000 10.0.0.5 -oA scan  # all ports\n```"
        self.assertEqual(manuals.unknown_flags(good), {})
        self.assertEqual(manuals.unknown_flags("Run `nmap --scan-all 10.0.0.5`"), {"nmap": ["--scan-all"]})
        self.assertEqual(manuals.unknown_flags("```\nnmap -sV --scr"), {})  # answer cut off mid-word

    def test_invented_options_are_reported(self):
        with mock.patch("llm_backend.stream_generate", return_value=iter(["Use `nmap --scan-all 10.0.0.5`"])):
            self.assertIn("Not in the nmap manual", self.ask("how do I scan all ports with nmap?"))

    @unittest.skipUnless(os.path.exists("/usr/share/exploitdb/files_exploits.csv"), "needs Exploit-DB")
    def test_exploit_db(self):
        self.assertIn("EDB-49757", self.ask("exploits for vsftpd 2.3.4"))
        import manuals
        self.assertIn("Log4j", manuals.find_exploits("what is CVE-2021-44228"))
        self.assertIn("No entry", manuals.find_exploits("find exploits for foobarbaz 9"))
        for question in ("what is an exploit", "how do I exploit sql injection", "how do I use searchsploit"):
            self.assertEqual(manuals.find_exploits(question), "", question)

    def test_other_websites_are_refused(self):
        for origin in ("https://evil.example", "null"):
            self.assertEqual(self.client.get("/model", headers={"Origin": origin}).status_code, 403)
        self.assertEqual(self.client.get("/model", headers={"Host": "evil.example"}).status_code, 400)
        self.assertEqual(self.client.get("/model", headers={"Origin": "http://127.0.0.1:8000"}).status_code, 200)


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]], verbosity=2)
