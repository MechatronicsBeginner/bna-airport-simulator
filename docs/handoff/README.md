# How work passes from one AI to another

Claude leads this project. When Claude's usage runs out, another AI goes on with the same job, and Claude takes it back later.
Gemini is the second AI for now. Everything here works the same for any other that can edit files and run commands.

## The idea

1. **GitHub is the only truth.** Claude works in a cloud computer that disappears, Gemini on Peter's laptop. They share nothing else. Usage
   ends without a warning, so the handover is not a last act: every push is one.
2. **One job, one holder.** Two AIs never work on the same job at the same time. Each has its own branch, so nobody can overwrite anybody:
   `job/x` is Claude's, `gemini/x` continues it. The last pushed commit of the job is where the next one starts.
3. **Some files are closed.** `tools/handoff/zones.tsv` says who may change what. The second AI writes game code. It does not touch shared
   settings, contracts between modules, or files that tools made.
4. **The same check for everybody.** `handoff.gd -- check` before a handover, and GitHub runs the quick tests on every push with the same engine.
   That is the referee: what fails there is broken, whatever it did on somebody's own computer.

| File | What it is for | Who writes it |
| --- | --- | --- |
| `AGENTS.md` | The rules. Gemini, Copilot and Claude all read it by themselves | Claude |
| `docs/handoff/jobs/<job>.md` | Where one job stands, right now | The holder, with every push |
| `docs/handoff/knowledge.md` | What has been learned and what Peter wants | Everybody adds, facts only |
| `tools/handoff/zones.tsv` | Who may change what | Claude |
| `tools/handoff/handoff.gd` | `start`, `take`, `check`, `give` | Claude |

## You take over (Gemini, Copilot or another)

1. The working copy is clean, and no Godot editor is open.
2. `handoff.gd -- start` shows the open jobs. It also makes the engine's cache, which takes several minutes in a new copy.
3. `handoff.gd -- take <job> gemini`. It makes `gemini/<job>` from the newest state, writes your name into the job file and pushes, which
   tells Claude at once that the job is yours.
4. Read the job file, then what it names. Do the next step that is not marked **Claude**. One step at a time.
5. After each step: import, tests of that kind, job file, commit, push.
6. Stop when a step needs a closed file, a new dependency or a decision by Peter. Write it under "Needed from others" and take the next step
   that does not depend on it.
7. At the end, or when your own usage gets low: `handoff.gd -- give`. If the check cannot pass: say in the job file what is broken, then
   `give unfinished`. If you are cut off before that, nothing is lost but the work since your last push.

Peter plays your state straight from the folder with `G --path .`. You build no versions and change no version number.

## Claude comes back

Claude may wake up by itself when its usage returns, in the middle of a turn, while the other AI is still at work.

1. Before the next edit: `git fetch`, then look for `origin/gemini/<job>` and `origin/copilot/<job>` with commits you do not have. `remind.sh`
   does this after your commands, but only in sessions that start inside the repository folder. Project threads start one folder above and
   never see it, so look yourself: `handoff.gd -- start` after every pause.
2. If its job file still names the other AI as holder and its last commit is under two hours old, it is probably still working. Leave the
   job alone, ask Peter, and do something else.
3. Otherwise secure your own leftovers first: commit them on `job/<job>`. Then `git merge origin/gemini/<job>`. Never rebase, never force.
4. Conflicts, by kind of file: see the next section. Then import, all quick tests, and the long tests if `flight/` changed.
5. **Review what came in** like the work of a new colleague: `git diff <takeover commit>..origin/gemini/<job>`. Look for tests made weaker,
   numbers in code, changed closed files, and changes nobody asked for.
6. Do what "Needed from others" asks, set the holder to claude, push.

## What breaks in Godot when two agents work, and what prevents it

| What happens | Why | What we do |
| --- | --- | --- |
| "Could not find type", "Identifier not declared" in correct code | `.godot/` holds the list of classes and packed pictures. It is not on GitHub and goes stale after a pull | `start`, `take` and `check` import by themselves. By hand: `--import` |
| Every settings, scene and import file changes at once | Another Godot version, the .NET version, or an open editor saved them | One exact version, checked by `start` and by a test. No open editor |
| A script or scene is found under the wrong file, or not at all | `.uid` missing, copied or invented | A test looks for missing, double and left-over ids |
| `project.godot` loses settings | The engine writes it anew, and git merges it line by line without understanding it | Only Claude changes it. After a conflict: take Claude's, add the other change by hand |
| `.res`, `.glb`, pictures: "both modified" | Binary files cannot be merged | Only Claude's tools make them. After a conflict: never pick at random, run the tool again |
| Tables made by a tool contradict each other (`taxi.json`, `road_lanes.tsv`, `assets/**`) | They were edited by hand or merged line by line | Marked "made" in the zones. Change the tool or its input and run it again |
| A scene points at files that are gone | Renamed on one side, used on the other | A test follows every link in scenes and scripts |
| `.import` files change although nobody touched the picture | Import settings of another version or an editor | `git checkout` them, do not commit |

Conflicts in ordinary code: keep both intentions, never both texts. Read both job files first.

## What the physics need

The flight model is our own (`flight/`, section 4 of the blueprint). Godot's physics engine and Jolt are not used at all, so no setting of theirs
matters, and nobody may bring them in.

- It runs 125 steps a second of game time, whatever the picture does. Never tie it to frames.
- A change in `flight/` or `data/aircraft/` moves every landing, every taxi time and every test. `check` then runs the long tests against measured
  flights too, which takes 3 to 10 minutes. Change physics in commits of their own, never together with anything else.
- Never move a pass mark, a tolerance or a measured value to make a test pass. If the physics miss it, say so in the job file.
- The same seed gives the same flight on the same computer. Between Windows and Linux the last digits may differ, so never compare exact numbers from two
  computers, and never put exact results into a test. Use the tolerances that are there.
- New state in an aircraft must be in its save too. The test "saves list every variable" finds what is missing.

## Setting up the laptop, once

Peter does this in PowerShell. The folder must not lie in Google Drive: Drive and git both move files, and they would damage each other's work.

```
winget install --id Git.Git -e
```

Close PowerShell, open it again, and go on. The clone is about 1.5 GB, and a browser window asks for the GitHub sign-in.

```
git clone https://github.com/MechatronicsBeginner/bna-airport-simulator C:\BNA\game
curl.exe -L -o C:\BNA\godot.zip https://github.com/godotengine/godot/releases/download/4.8-stable/Godot_v4.8-stable_win64.exe.zip
(Get-FileHash C:\BNA\godot.zip).Hash -eq "A7E86C1DCBF8A1846F5F26C3D35A2BDD222459B5FC74C52F13F4422941E38001"
Expand-Archive C:\BNA\godot.zip C:\BNA\godot
```

The third line must say `True`. Then open `C:\BNA\game` in Antigravity. Leave its permissions on "Request Review",
never "Turbo". Do not approve a command that contains `git push --force`, `git push -f`, `git reset --hard` or `git clean`. A list of denied commands is
no real lock on Windows: there a rule fits only when the whole line is the same
([permissions](https://antigravity.google/docs/permissions?app=antigravity)), so `git clean` would not stop `git clean -fd`.

## What Peter says

To hand over, in Antigravity:

> Claude is out of usage and you take over. Read AGENTS.md and docs/handoff/README.md, run the start command, tell me in three sentences which job is
> open and what the next step is, then take the job as gemini and go on.

To hand back, first in Antigravity, then to Claude:

> Finish this step, bring the job file up to date and run the give command. Tell me what it printed.

> Gemini has given the job back. Merge it, review it and go on.

## Which AI for what

Looked up on December 24, 2026. These plans change often, so look again when something does not fit.

- **Gemini**: through Google Antigravity (app or the command `agy`). Google AI Pro has a quota that comes back every five hours, up to a weekly
  limit ([plans](https://antigravity.google/docs/plans/)). Google gives no numbers, and users with student plans report both full and
  smaller limits. The older Gemini CLI no longer serves these plans. It reads `AGENTS.md` by itself
  ([rules](https://antigravity.google/docs/rules/)).
  On December 24 Peter's plan showed as "Google AI Pro, Trial": only Gemini Helium and Hydrogen, with a smaller quota.
  Use **Helium, High**. Extra High is for a fault that High did not solve: it costs about two thirds more for little gain
  ([measured](https://agentspulse.github.io/tutorials/gemini-helium-benchmarks/)). Do not use Medium or Low for game code.
- **GitHub Copilot Student**: 200 credits a month, worth $2, so perhaps one or two small jobs. Use it for a fix in one or two files, not for a job.
- A chat window without access to files cannot take over. It can only answer questions.
