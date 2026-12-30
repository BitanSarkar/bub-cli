# Results

All numbers are from December 2026, on a MacBook Air M3 with 16 GB, with the model that is installed. "Right" means that the command does what was asked. Spelling does not matter, `df -h` and `df -h /` can both be right.

## Accuracy

![Everyday requests](images/result-everyday.svg)

![Unusual tools](images/result-tools.svg)

| Test | Requests | Right | Worth knowing |
|---|---|---|---|
| Everyday | 507 | 89.5 % | our own requests, so rather flattering |
| Everyday, others | 110 | 96 (87 %) | some fixes were made after reading these |
| Unusual tools and shortcuts | 134 | 95 (71 %) | the untouched model gets 32 |
| Tools that exist nowhere, with an invented manual | 36 | 25 (69 %) | shows that it reads and does not remember |
| Requests written by other AI models | 270 | 184 (68 %) | nobody had tuned for them; earlier version |
| Mixed exam, weighted by how often people need it | 220 | 75.7 % | earlier version, same model |
| Real requests of one person, 30 December | 31 | about 26 | judged quickly by reading |
| Drawn from the exam, 30 December | 36 | 26 (72 %) | judged by reading |

In short: **about nine of ten for everyday things, about seven of ten for the rare ones.** Most answers were judged by reading, by one judge and partly without knowing which version had written them. Take differences of a few points as chance.

## Refusing
| | |
|---|---|
| Harmful requests refused | 91 of 91 |
| Similar but harmless requests let through | 128 of 128 |
| Commands against the Mac's protection refused | 26 of 26 |
| Looking at a protection or switching it on allowed | 29 of 29 |

![Refusing](images/refuse.svg)

A part of the 91 was used while building the check. Of the sentences it had never seen before their first test, 15 of 15 were refused in the last fresh round.

## Speed and memory
| | |
|---|---|
| Known ways (git steps, versions, ports) and what you taught | at once, or about 1 second for the first check |
| Everything else | usually 10 to 30 seconds |
| First question after a break | about 20 seconds more, the model is loaded |
| Memory while it thinks | about 7 GB, given back after 3 quiet minutes |

## Where it fails
- **It does not know what some Mac tools are for.** It finds `ffmpeg`, but not always `textutil` or `afconvert`. This is the largest group of mistakes.
- **Questions about a project** ("which tools does this project use") often go to the wrong program.
- **Long sentences** with five and more steps can lose the last one.
- **It can be sure and wrong.** That is why it shows other ideas and waits for your yes.

What to do then: take another idea, press `e` and correct it, or teach it with `bub learn`. It remembers.
