import shlex
import tempfile
import unittest
from pathlib import Path

from support import PS, SESSION, OTHER_SESSION, FakeClock, FakeRunner, failed, ok, processes, run_verb
from test_launch import GET, PROMPT, READ, SEND, SENT, SHELL_ONLY, launch, scenario, screen, terminal
from test_relaunch import NEW_AGENT, NEW_SHELL, OLD_SHELL, RESUME_COMMAND, record as relaunch_record, relaunch, resume_scenario
from test_whois import app_runner, record

AGY_SCREEN = "Gemini 4 Neon (High)\n> \n"
AGY_STATUS = {"app": "antigravity", "state": "idle"}
CLEAR = ("hc", "label", "t7", "herdr.agent=", "claude.session=", "--json")


def agy_scenario(command):
    return scenario(
        {
            SEND: None,
            CLEAR: ok({}),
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
        scenario[CLEAR] = ok({})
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


AGY_ARGS = "agy --dangerously-skip-permissions --model gemini-4-neon-high"
LABEL = ("hc", "label", "t7")


def label_call(session=SESSION, cwd="/tmp/repo", name="", model="gemini-4-neon-high", effort="high"):
    return (
        *LABEL,
        "herdr.agent=agy",
        f"claude.session={session}",
        f"claude.cwd={cwd}",
        f"claude.name={name}",
        f"claude.model={model}",
        f"claude.effort={effort}",
        "--json",
    )


def agent_table(args=AGY_ARGS, pid=810):
    return processes(
        (800, 1, "pts/3", "/usr/bin/bash -i"), (pid, 800, "pts/3", args)
    )


def proc_tree(directory, pid=810, session=SESSION, cwd="/tmp/repo"):
    root = Path(directory, "proc", str(pid))
    (root / "fd").mkdir(parents=True)
    if session:
        (root / "fd" / "46").symlink_to(
            f"/home/user/.gemini/antigravity-cli/presence/{session}.lock"
        )
    (root / "cwd").symlink_to(cwd)
    return Path(directory, "proc")


def launch_with_proc(responses, *argv, table=None, session=SESSION):
    home = tempfile.TemporaryDirectory()
    clock = FakeClock()
    runner = FakeRunner(responses, clock=clock)
    code, out = run_verb(
        ["--backend", "app", "launch", "--in", "t7", "--agent", "agy", *argv],
        runner,
        clock=clock,
        home=home.name,
        proc=proc_tree(home.name, session=session),
    )
    home.cleanup()
    return runner, code, out


class RecordAgy(unittest.TestCase):
    def launching(self, table=None, labels=None, command=AGY_ARGS):
        responses = agy_scenario(command)
        responses[PS] = [SHELL_ONLY, table or agent_table()]
        responses[("hc", "wait", "t7", "--timeout", "1", "--json", "--output", "herdr-pace-sentinel")] = ok(
            {"ended": False, "reason": "timeout", "terminal": "t7"}
        )
        return {**responses, **(labels or {})}

    def test_launch_labels_the_terminal_with_the_conversation_of_the_agent(self):
        responses = self.launching(labels={label_call(name="scout"): ok({})})
        runner, code, out = launch_with_proc(responses, "--model", "neon", "--name", "scout")
        self.assertEqual(code, 0)
        self.assertEqual(out["recorded"]["claude.session"], SESSION)
        self.assertEqual(out["recorded"]["herdr.agent"], "agy")
        self.assertEqual(runner.ran(*LABEL), [label_call(name="scout")])

    def test_launch_reads_the_session_of_a_resume_from_its_argument_without_a_lock(self):
        args = f"agy --resume {OTHER_SESSION} --dangerously-skip-permissions --model gemini-4-neon-high"
        responses = self.launching(table=agent_table(args), labels={label_call(session=OTHER_SESSION): ok({})})
        runner, code, out = launch_with_proc(responses, "--model", "neon", session=None)
        self.assertEqual(code, 0)
        self.assertEqual(out["recorded"]["claude.session"], OTHER_SESSION)

    def test_launch_blanks_the_model_and_effort_of_an_agent_started_without_them(self):
        label = label_call(model="", effort="")
        responses = self.launching(
            table=agent_table("agy --dangerously-skip-permissions"),
            labels={label: ok({})},
            command="agy --dangerously-skip-permissions",
        )
        runner, code, out = launch_with_proc(responses)
        self.assertEqual(code, 0)
        self.assertEqual(runner.ran(*LABEL), [label])

    def test_launch_takes_the_effort_of_a_plain_model_from_its_flag(self):
        args = "agy --dangerously-skip-permissions --model claude-sonnet-5-5 --effort high"
        label = label_call(model="claude-sonnet-5-5")
        responses = self.launching(table=agent_table(args), labels={label: ok({})}, command=args)
        runner, code, out = launch_with_proc(responses, "--model", "claude-sonnet-5-5", "--effort", "high")
        self.assertEqual(code, 0)
        self.assertEqual(runner.ran(*LABEL), [label])

    def test_launch_still_succeeds_when_labelling_fails(self):
        responses = self.launching(labels={label_call(): failed(1, text="boom")})
        _, code, out = launch_with_proc(responses, "--model", "neon")
        self.assertEqual(code, 0)
        self.assertIsNone(out["recorded"])
        self.assertIn("record_failed", out)

    def test_a_failed_recording_clears_the_kind_and_session_of_an_earlier_agent(self):
        responses = self.launching(labels={CLEAR: ok({})})
        runner, code, out = launch_with_proc(responses, "--model", "neon", session=None)
        self.assertEqual(code, 0)
        self.assertEqual(runner.ran(*LABEL), [CLEAR])

    def test_a_failed_clear_does_not_fail_the_launch(self):
        responses = self.launching(labels={CLEAR: failed(1, text="boom")})
        _, code, out = launch_with_proc(responses, "--model", "neon", session=None)
        self.assertEqual(code, 0)
        self.assertIsNone(out["recorded"])

    def test_launch_records_nothing_when_no_conversation_shows_up(self):
        responses = self.launching(labels={CLEAR: ok({})})
        runner, code, out = launch_with_proc(responses, "--model", "neon", session=None)
        self.assertEqual(code, 0)
        self.assertIsNone(out["recorded"])
        self.assertEqual(out["record_failed"], "no agy conversation found to record")

    def test_launch_of_another_agent_labels_nothing(self):
        runner, code, out = launch(scenario(), "--agent", "claude", "--model", "sonnet", "--effort", "high")
        self.assertEqual(code, 0)
        self.assertNotIn("recorded", out)
        self.assertEqual(runner.ran(*LABEL), [])

    def test_relaunch_labels_the_resumed_terminal(self):
        command = "agy --resume saved-id --dangerously-skip-permissions --model gemini-4-neon-high"
        scenario = resume_scenario()
        new_agent = processes(
            (801, 1, "pts/3", "/usr/bin/bash -i"), (811, 801, "pts/3", command)
        )
        scenario[PS] = [OLD_SHELL, OLD_SHELL, OLD_SHELL, OLD_SHELL, NEW_SHELL, new_agent]
        scenario.pop(("hc", "send", "t7", f"cd /tmp/repo && {RESUME_COMMAND}", "--json"))
        scenario[("hc", "send", "t7", f"cd /tmp/repo && {command}", "--json")] = ok({})
        scenario[GET][-2] = relaunch_record(pid=801, reported=False, status=AGY_STATUS)
        scenario[READ] = [screen("user@host:~/repo$ \n"), screen(PROMPT), screen(PROMPT), screen(AGY_SCREEN)]
        scenario[label_call(session="saved-id")] = ok({})
        runner, _, code, out = relaunch(
            scenario, "--resume-session", "saved-id", "--agent", "agy", "--model", "neon"
        )
        self.assertEqual(code, 0)
        self.assertEqual(out["recorded"]["claude.session"], "saved-id")
        self.assertEqual(out["recorded"]["claude.cwd"], "/tmp/repo")


class WhoisIgnoresLabelsOfAnotherAgent(unittest.TestCase):
    def whois(self, labels, args, status):
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        table = processes((800, 1, "pts/3", "-bash"), (820, 800, "pts/3", args))
        _, out = run_verb(
            ["--backend", "app", "whois", "t7"],
            app_runner(record(labels=labels, status=status), table),
            home=home.name,
        )
        return out

    def test_labels_naming_agy_are_used_by_a_running_agy(self):
        labels = {
            "herdr.agent": "agy",
            "claude.session": OTHER_SESSION,
            "claude.model": "gemini-4-neon-low",
            "claude.effort": "low",
        }
        out = self.whois(labels, "agy", AGY_STATUS)
        self.assertEqual(out["session"], OTHER_SESSION)
        self.assertEqual(out["session_source"], "label")
        self.assertEqual(out["effort"], "low")

    def test_labels_naming_agy_are_ignored_by_a_running_claude(self):
        labels = {"herdr.agent": "agy", "claude.session": OTHER_SESSION, "claude.model": "gemini-4-neon-low"}
        out = self.whois(labels, f"claude --resume {SESSION} --model opus", None)
        self.assertEqual(out["kind"], "claude")
        self.assertEqual(out["session"], SESSION)
        self.assertEqual(out["session_source"], "argv")
        self.assertEqual(out["model"], "opus")
        self.assertIn("the terminal labels name agy, not claude; labels ignored", out["degraded"])

    def test_unkinded_labels_are_claudes_and_ignored_by_a_running_agy(self):
        labels = {"claude.session": OTHER_SESSION, "claude.model": "opus"}
        out = self.whois(labels, f"agy --resume {SESSION}", AGY_STATUS)
        self.assertEqual(out["session"], SESSION)
        self.assertIsNone(out["model"])

    def test_a_terminal_without_any_agent_labels_gets_no_kind_note(self):
        out = self.whois({"where": "Project / Worker"}, f"agy --resume {SESSION}", AGY_STATUS)
        self.assertEqual(out["session"], SESSION)
        self.assertNotIn("labels ignored", " ".join(out["degraded"]))
