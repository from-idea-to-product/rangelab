# RangeLab

English | [简体中文](README.zh-CN.md)

**A golf swing cutter that improves by rewriting its own rules, not by training a network.**

RangeLab looks for the real shots in a practice video and cuts each one into a clip. It is also a worked example of **Heuristic Learning (HL)**: a coding agent reads failures, edits code, and replays a benchmark until the worst case gets better.

![Replay with truth and detections on one timeline](docs/replay.jpg)

*Simulated 1080p session. Top line: truth. Bottom line: detected impacts and the clips cut around them. The orange dot is a practice swing, correctly left out. Labels are in Chinese.*

## Heuristic Learning in one minute

The term comes from Jiayi Weng's essay [Learning Beyond Gradients](https://trinkle23897.github.io/learning-beyond-gradients/). What gets updated is ordinary code, and there is no backpropagation.

| | Neural network training | Heuristic Learning |
|---|---|---|
| What changes | Weights | Rules, signals, and tests in code |
| Feedback | A loss | Scores, logs, replays, failed examples |
| Update | A gradient step | A code edit aimed at a failure |
| Memory | Inside the weights | Experiment logs and regression sets you can read |

Golf practice suits it well: a video can be replayed exactly, every shot has a true impact frame, and each mistake can be inspected.

## The method

Two loops share one frozen judge.

```mermaid
flowchart LR
    J["Frozen judge<br/>videos, truth, scorer"] --> R
    P["Current rules"] --> R["Replay and score"]
    R --> F["Collect<br/>failures"]
    F --> E["Edit rules to<br/>fix them"]
    E --> K{"Better<br/>worst case?"}
    K -- "yes" --> P
    K -- "stuck" --> A["Agent studies what<br/>rules cannot fix"]
    A --> N["Add or change<br/>a signal"]
    N --> P
    K -- "ready" --> T["Freeze code, then<br/>test on fresh videos"]
    T -- "now a<br/>regression set" --> A

    classDef judge fill:#ede7f6,stroke:#7e57c2,color:#111
    classDef inner fill:#e0f2f1,stroke:#26a69a,color:#111
    classDef outer fill:#fff3e0,stroke:#fb8c00,color:#111
    class J,T judge
    class P,R,F,E,K inner
    class A,N outer
```

*Green: inner loop, automatic. Orange: outer loop, the coding agent. Purple: the judge and the final test.*

The **inner loop** is [`learn.py`](learn.py). It tightens a rule that caused a false alarm, loosens or adds a rule to recover a miss, and also tries deleting and reordering rules. Rules live in a tiny language ([`programs.py`](programs.py)): at most six rules, at most four conditions each, thresholds from a fixed list. Every candidate is saved as readable Python.

The **outer loop** is a coding agent working in a session. It does what the inner loop cannot: invent a new signal. This repository holds its results, not a background agent that runs by itself.

### Seven working rules

1. **Freeze the judge.** The agent may change the detector. It may not change the inputs, the truth, or the scorer.
2. **Optimize the worst group, not the average.** Seven groups cover real and simulated video, camera angles, resolution, and camera shake. The goal is $\max_{\pi}\min_{d} F_1(\pi, d)$.
3. **Turn every failure into an edit.** Each false alarm or miss carries its signal values, so the next edit is aimed, not random.
4. **Make complexity pay.** When scores tie, the shorter program wins. Deleting a rule is always one of the options.
5. **When the search stalls, change the signals.** More threshold tuning will not add missing information.
6. **A test set works once.** After you look at it, it is a regression set. Make new data for the next claim.
7. **Human help does not count.** Clips that need a person to confirm are stored apart and never raise the automatic score.

## What happened

| Search | Programs tried | Worst-group F1, development | What the agent changed first |
|---|---:|---:|---|
| Starting point: accept either detector | 1 | 73.17% | |
| 1. [`exploration`](runs/exploration) | 523 | 96.86% | |
| 2. [`visual`](runs/visual) | 452 | 97.92% | Added two signals: does the peak stand out, and do departures repeat |
| 3. [`final`](runs/final) | 37 | 97.92% | Put the repeat rule back, because the search had dropped it and leaned on sound |

The 1,012 programs include repeats across searches. In the third search, none of the 31 automatic edits beat the program the agent had put together.

Three detectors followed. **A** is the searched policy. **B** compares up to three ball positions and rejects a swing when the ball is still there. **C** adds a relative size check for small, distant balls.

| Worst-group F1 | A | B | C |
|---|---:|---:|---:|
| Development | 97.92% | 97.92% | 97.92% |
| Earlier test set, now regression | 88.89% | 95.24% | 95.24% |
| **Four fresh videos, scored after the freeze** | not run | **72.73%** | **72.73%** |

**The last row is the honest one.** Development scores had stopped moving, regression scores looked great, and fresh videos still showed a large gap.

### Lessons

- **Agreement can be worse than either signal.** Requiring both motion and ball departure scored 14.08%.
- **Evidence against matters.** Swing plus impact sound can be a practice swing while a neighbor hits. A ball still on the tee settles it.
- **One score can hide two different systems.** All 200 real-video hits came from the body motion rule. On clean 1080p simulation, none did: all 15 came from watching the ball. So the simulator has not yet shown that ball tracking works on real video.
- **Keep the bad results.** Failed rules, false alarms, and missed shots are all in [`runs`](runs) and [`checks`](checks). They are what the next round learns from.

## How the detector works

```mermaid
flowchart LR
    V["Practice video"] --> M["Body motion<br/>whole frame"]
    V --> C["Steady the camera"]
    V --> S["Impact sound"]
    C --> B["Find up to three<br/>ball positions"]
    B --> L["Watch each spot<br/>in original pixels"]
    M --> E["Candidate events"]
    L --> E
    S --> E
    E --> P["Learned rules<br/>policy.py"]
    P --> X{"Motion only, and<br/>ball still there?"}
    X -- yes --> R["Reject"]
    X -- no --> K["Keep"]
    L --> Q["Recover missed shots<br/>by relative size change"]
    Q --> K
    K --> O["Cut the clip"]
```

The rules the search produced are short enough to read: [`runs/final/policy.py`](runs/final/policy.py). The body motion score is a small linear model fitted earlier on GolfDB. Its weights did not change here.

## Results

Version C, automatic detections only. A hit is within 15 frames of the true impact at 30 fps. A usable clip covers address to finish and holds exactly one shot.

| Set | Hits | False alarms | Usable clips | F1 |
|---|---:|---:|---:|---:|
| **Fresh** simulated 1080p | 5 / 6 | 2 | 5 | 76.92% |
| **Fresh**, camera shake | 4 / 6 | 1 | 4 | 72.73% |
| **Fresh**, no sound | 5 / 6 | 1 | 5 | 83.33% |
| Regression, GolfDB real swings, 160 px | 200 / 206 | 1 | 191 | 98.28% |
| Regression, simulated 360p | 29 / 29 | 0 | 29 | 100% |
| Regression, simulated 1080p | 15 / 15 | 0 | 15 | 100% |

**Read these with care:**

- The three fresh rows use the same six shots, so the sample is very small.
- GolfDB clips hold one swing each. They say nothing about false alarms per hour in a long practice.
- The one real 1080p phone video tried was **missed** by the automatic detector.
- Long real practices and live use on a phone have not been tested.

## Try it

You need Python 3.12 and FFmpeg with `ffprobe`. No GPU, model API, or dataset download.

```sh
python3.12 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt

python3 process.py hd/media/bay8291130.mp4 --out demo   # included sample
python3 process.py practice.mp4 --out my-session        # your own video
```

Clips are written to `automatic/`. If nothing is found, up to three guesses go to `review/`. A fixed camera with the ball, the whole body, and the original sound works best.

**Check and repeat the experiments:**

```sh
python3 verify.py                                          # files, truth, scorer, clips
python3 reproduce.py --skip-search --out work/replay       # replay every published score
python3 learn.py --root fixtures --out work/search --rounds 12   # run your own search
```

A full `reproduce.py` also compares the search logs byte by byte. On an Apple silicon Mac it stops there, because tiny rounding differences change some log lines. The chosen programs and all replayed scores still match.

## Where things are

| Path | What it holds |
|---|---|
| `learn.py`, `programs.py`, `hybrid.py` | Search loop, rule language, candidate events |
| `signals.py`, `robust.py`, `occupancy.py` | Signals, version B, version C |
| `bench.py`, `lab/score.py`, `protocol.json` | The frozen judge |
| `runs/` | Every program tried, every score, every miss |
| `simulator/`, `hd/`, `legacy/`, `wide/`, `confirm/` | Blender simulator and 32 videos with truth |
| `fixtures/` | Measured signals, so you can search without decoding video |

Full notes on options, data preparation, and rendering are in [docs/details.zh-CN.md](docs/details.zh-CN.md) (Chinese).

## Next

- **Build a real 1080p practice benchmark** with full sessions, and measure false alarms per hour, shots found behind obstructions, and usable clips.
- **Let the agent change the whole detector**, not only rules and thresholds. Freeze only the inputs, truth, scorer, and compute budget.

## Credits

Heuristic Learning: [Jiayi Weng](https://trinkle23897.github.io/learning-beyond-gradients/). Real swing data: [GolfDB](https://github.com/wmcnally/golfdb) and [GolfPosePro](https://github.com/ryanboscobanze/GolfPosePro). No real footage is included here. Check the source licenses before any commercial use.
