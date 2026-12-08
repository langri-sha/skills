import shlex
import tempfile
import unittest
from pathlib import Path

from support import PS, SESSION, FakeClock, FakeRunner, ok, processes, run_verb
from test_launch import GET, PROMPT, READ, SEND, SENT, launch, scenario, screen, terminal
from test_relaunch import NEW_AGENT, NEW_SHELL, OLD_SHELL, RESUME_COMMAND, record as relaunch_record, relaunch, resume_scenario
from test_whois import app_runner, record

AGY_SCREEN = "Gemini 4 Neon (High)\n> \n"
AGY_STATUS = {"app": "antigravity", "state": "idle"}


def agy_scenario(command):
    return scenario(
        {
            SEND: None,
            ("hc", "send", "t7", command, "--json"): SENT,
            GET: [terminal(), terminal(AGY_STATUS)],
            READ: [screen(PROMPT), screen(AGY_SCREEN)],
        }
    )


class LaunchAgy(unittest.TestCase):
    def test_skips_permissions_by_default(self):
        command = "agy --dangerously-skip-permissions"
        _, code, out = launch(agy_scenario(command), "--agent", "agy")
        self.assertEqual(code, 0)
        self.assertEqual(out["command"], command)

    def test_folds_the_effort_into_the_model_id_of_an_alias(self):
        command = "agy --dangerously-skip-permissions --model gemini-4-neon-xhigh"
        _, code, out = launch(
            agy_scenario(command), "--agent", "agy", "--model", "neon", "--effort", "xhigh"
        )
        self.assertEqual(code, 0)
        self.assertEqual(out["command"], command)

    def test_a_bare_alias_runs_at_high_effort(self):
        command = "agy --dangerously-skip-permissions --model gemini-4-carbon-high"
        _, code, out = launch(agy_scenario(command), "--agent", "agy", "--model", "carbon")
        self.assertEqual(code, 0)
        self.assertEqual(out["command"], command)

    def test_a_full_model_id_passes_through_unchanged(self):
        command = "agy --dangerously-skip-permissions --model gemini-4-hydrogen-low"
        _, code, out = launch(
            agy_scenario(command), "--agent", "agy", "--model", "gemini-4-hydrogen-low"
        )
        self.assertEqual(code, 0)
        self.assertEqual(out["command"], command)

    def test_an_explicit_effort_replaces_the_one_in_the_model_id(self):
        command = "agy --dangerously-skip-permissions --model gemini-4-neon-low"
        _, code, out = launch(
            agy_scenario(command),
            "--agent",
            "agy",
            "--model",
            "neon-high",
            "--effort",
            "low",
        )
        self.assertEqual(code, 0)
        self.assertEqual(out["command"], command)

    def test_refuses_an_effort_the_model_family_is_not_listed_at(self):
        runner, code, out = launch(
            {}, "--agent", "agy", "--model", "carbon", "--effort", "xhigh"
        )
        self.assertEqual(code, 2)
        self.assertEqual(out["error"], "usage")
        self.assertEqual(runner.calls, [])

    def test_refuses_a_model_id_that_already_carries_an_unlisted_effort(self):
        runner, code, out = launch({}, "--agent", "agy", "--model", "gemini-4-carbon-max")
        self.assertEqual(code, 2)
        self.assertEqual(out["error"], "usage")
        self.assertEqual(runner.calls, [])

    def test_reads_an_effort_regardless_of_case(self):
        command = "agy --dangerously-skip-permissions --model gemini-4-neon-high"
        _, code, out = launch(
            agy_scenario(command), "--agent", "agy", "--model", "neon", "--effort", "HIGH"
        )
        self.assertEqual(code, 0)
        self.assertEqual(out["command"], command)

    def test_passes_another_model_and_its_effort_through(self):
        command = (
            "agy --dangerously-skip-permissions --model claude-sonnet-5-5 --effort high"
        )
        _, code, out = launch(
            agy_scenario(command),
            "--agent",
            "agy",
            "--model",
            "claude-sonnet-5-5",
            "--effort",
            "high",
        )
        self.assertEqual(code, 0)
        self.assertEqual(out["command"], command)

    def test_passes_the_prompt_as_the_interactive_prompt(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "prompt"
            prompt = "read $(the brief)\nthen act"
            path.write_text(prompt)
            expected = ["agy", "-i", prompt, "--arg-one"]
            responses = agy_scenario(shlex.join(expected))
            _, code, out = launch(
                responses,
                "--agent",
                "agy",
                "--no-permission-flag",
                "--arg=--arg-one",
                "--prompt-file",
                str(path),
            )
            self.assertEqual(code, 0)
            self.assertEqual(shlex.split(out["command"]), expected)


class WhoisAgy(unittest.TestCase):
    def test_resume_command_uses_the_session_from_the_flag(self):
        rec = record(labels={}, status=AGY_STATUS)
        table = processes(
            (800, 1, "pts/3", "-bash"),
            (820, 800, "pts/3", f"agy --resume {SESSION} --model gemini-4-neon --effort high"),
        )
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        _, out = run_verb(
            ["--backend", "app", "whois", "t7"], app_runner(rec, table), home=home.name
        )
        self.assertEqual(out["kind"], "agy")
        self.assertEqual(out["session"], SESSION)
        self.assertEqual(out["effort"], "high")
        self.assertEqual(
            out["resume"]["command"],
            f"agy --resume {SESSION} --dangerously-skip-permissions "
            "--model gemini-4-neon-high",
        )

    def test_finds_an_agent_running_under_the_binary_name(self):
        rec = record(labels={}, status=AGY_STATUS)
        table = processes(
            (800, 1, "pts/3", "-bash"),
            (820, 800, "pts/3", f"/opt/agy/antigravity --resume {SESSION}"),
        )
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        _, out = run_verb(
            ["--backend", "app", "whois", "t7"], app_runner(rec, table), home=home.name
        )
        self.assertEqual(out["session"], SESSION)
        self.assertEqual(out["agent_pid"], 820)

    def test_the_effort_of_a_model_id_is_not_shadowed_by_words_in_the_prompt(self):
        rec = record(labels={}, status=AGY_STATUS)
        table = processes(
            (800, 1, "pts/3", "-bash"),
            (
                820,
                800,
                "pts/3",
                f"agy --resume {SESSION} --model gemini-4-neon-low -i read --effort max",
            ),
        )
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        _, out = run_verb(
            ["--backend", "app", "whois", "t7"], app_runner(rec, table), home=home.name
        )
        self.assertEqual(out["effort"], "low")
        self.assertEqual(
            out["resume"]["command"],
            f"agy --resume {SESSION} --dangerously-skip-permissions "
            "--model gemini-4-neon-low",
        )

    def test_finds_the_transcript_by_session_id(self):
        rec = record(labels={}, status=AGY_STATUS)
        table = processes(
            (800, 1, "pts/3", "-bash"), (820, 800, "pts/3", f"agy --resume {SESSION}")
        )
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        logs = Path(
            home.name, ".gemini", "antigravity-cli", "brain", SESSION, ".system_generated", "logs"
        )
        logs.mkdir(parents=True)
        (logs / "transcript.jsonl").write_text("{}")
        _, out = run_verb(
            ["--backend", "app", "whois", "t7"], app_runner(rec, table), home=home.name
        )
        self.assertEqual(out["transcript"], str(logs / "transcript.jsonl"))

    def test_a_fresh_session_cannot_be_resumed_without_its_presence_lock(self):
        rec = record(labels={}, status=AGY_STATUS)
        table = processes((800, 1, "pts/3", "-bash"), (820, 800, "pts/3", "agy"))
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        _, out = run_verb(
            ["--backend", "app", "whois", "t7"], app_runner(rec, table), home=home.name
        )
        self.assertEqual(out["kind"], "agy")
        self.assertIsNone(out["resume"])

    def test_reads_the_session_of_a_fresh_agent_from_its_presence_lock(self):
        rec = record(labels={}, status=AGY_STATUS)
        table = processes((800, 1, "pts/3", "-bash"), (820, 800, "pts/3", "agy"))
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        descriptors = Path(home.name, "proc", "820", "fd")
        descriptors.mkdir(parents=True)
        (descriptors / "7").symlink_to("/dev/null")
        (descriptors / "46").symlink_to(
            f"/home/user/.gemini/antigravity-cli/presence/{SESSION}.lock"
        )
        _, out = run_verb(
            ["--backend", "app", "whois", "t7"],
            app_runner(rec, table),
            home=home.name,
            proc=Path(home.name, "proc"),
        )
        self.assertEqual(out["session"], SESSION)
        self.assertEqual(out["session_source"], "presence-lock")
        self.assertEqual(
            out["resume"]["command"],
            f"agy --resume {SESSION} --dangerously-skip-permissions",
        )


class RelaunchAsAgy(unittest.TestCase):
    def test_resumes_a_saved_session_with_the_resume_flag(self):
        command = "agy --resume saved-id --dangerously-skip-permissions --model gemini-4-neon-high"
        scenario = resume_scenario()
        scenario[PS] = [OLD_SHELL, OLD_SHELL, OLD_SHELL, OLD_SHELL, NEW_SHELL, NEW_AGENT]
        scenario.pop(("hc", "send", "t7", f"cd /tmp/repo && {RESUME_COMMAND}", "--json"))
        scenario[("hc", "send", "t7", f"cd /tmp/repo && {command}", "--json")] = ok({})
        scenario[GET][-2] = relaunch_record(pid=801, reported=False, status=AGY_STATUS)
        scenario[READ] = [screen("user@host:~/repo$ \n"), screen(PROMPT), screen(PROMPT), screen(AGY_SCREEN)]
        _, _, code, out = relaunch(
            scenario, "--resume-session", "saved-id", "--agent", "agy", "--model", "neon"
        )
        self.assertEqual(code, 0)
        self.assertEqual(out["command"], command)
        self.assertIs(out["resumed"], True)

    def test_a_refused_effort_leaves_the_running_agent_alone(self):
        runner, kill, code, out = relaunch(
            resume_scenario(), "--agent", "agy", "--model", "carbon", "--effort", "xhigh"
        )
        self.assertEqual(code, 2)
        self.assertEqual(out["error"], "usage")
        self.assertIs(out["exited_agent"], False)
        self.assertEqual(runner.ran("hc", "keys"), [])
        self.assertEqual(kill.calls, [])
