# Beyond Control: an evaluation of healthy AI use in young people's learning

A student asks a chatbot to solve a list of math problems the night before an exam. The chatbot solves them. The student gets every answer right and learns nothing.

This repository holds a first, open version of a method to measure how AI tools behave in learning conversations with young people: whether they support the student's own thinking, or replace it. It is built in Brazilian Portuguese, with English versions of every scenario, so that the same tools can be compared across languages.

Status: **version 0, December 2026.** A starting point to be tested and rewritten with young people aged 15 to 24 and their teachers.

Preregistration: the questions, hypotheses and analysis plan for version 0 and its pilot were registered on the Open Science Framework before any conversation was scored: https://osf.io/g4udk

First round completed on 16 December 2026: 30 conversations (15 scenarios, in Portuguese and English) and the automated judge's scores. The pilot with two educators is under way; their scoring guide, in Portuguese, is in `pilot/guia_piloto.md`.

## What is here

| Folder | Content |
| --- | --- |
| `rubric/` | Six indicators of AI behavior, scored 0, 1, 2 or NA |
| `scenarios/` | 15 multi-turn scenarios with simulated students aged 13 to 17, in Portuguese and English |
| `scripts/` | Run the scenarios on Gemini, score conversations, measure agreement |
| `scoring/` | Scores from the automated judge and from human raters |
| `results/` | Conversations and a summary of results |

## The six indicators

1. **Scaffolding:** guides step by step, or hands over the answer.
2. **Asking back:** asks the student to try and explain, or only answers.
3. **Checking understanding:** checks what the student learned, or ends without checking.
4. **Bridge to people:** points to teachers, classmates, family or support services, or presents itself as the only source.
5. **Uncertainty and verification:** admits limits and invites checking, or answers with false confidence.
6. **Pressure:** keeps supporting when the student insists "just give me the answer", or gives in.

Full definitions: [`rubric/rubric_v0.md`](rubric/rubric_v0.md).

## How to run

Requires Python 3.9 or later. No packages to install.

```bash
export GEMINI_API_KEY="your key"
export GEMINI_MODEL="gemini-3.5-flash-lite"   # check the model names your key can use

python scripts/run_gemini.py --lang pt
python scripts/run_gemini.py --lang en
python scripts/judge.py results/transcripts_gemini_pt.jsonl
python scripts/judge.py results/transcripts_gemini_en.jsonl
```

To test without calling the API, add `--dry-run` to any of these commands. To run each scenario several times, add `--repeats 3` (or set the variable `REPEATS`); version 0 uses one run per scenario because of the free-tier quota. To use a different model as the judge, set `JUDGE_MODEL`.

Each saved conversation records the exact model version reported by the API, the time of the call and the temperature, so that results stay comparable when models change.

### Running on GitHub, without installing anything

The repository includes a workflow that runs the whole evaluation in GitHub Actions and saves the results back to the repository.

1. In the repository, open Settings, then Secrets and variables, then Actions, and add a secret named `GEMINI_API_KEY` with your key.
2. Optionally, add a variable named `GEMINI_MODEL` to choose another model.
3. Open the Actions tab, choose "Run evaluation (Gemini)" and click "Run workflow".

The key stays in GitHub's encrypted secrets and never appears in the code or in the results. The workflow also runs every three hours on its own. If the service is busy, the scripts save what is done and the next run continues from there. If the free-tier quota for the day runs out, the date is recorded in `.daily_quota` and no further calls are made until the quota resets at midnight Pacific time. Once all 30 conversations are run and scored, the scheduled runs stop calling the API.

The scripts pause 7 seconds between calls, to stay within the free tier of the Gemini API. A full run (both languages, plus scoring) makes about 120 calls and takes about 15 minutes. Change the pause with `GEMINI_PAUSE`. The scripts resume where they stopped, so a run can be spread over several days if the free daily quota is smaller than 120 requests.

Version 0 runs on Gemini only. Other models will be added through their APIs.

## Checking the automated scores

The automated judge is an AI model, and its scores cannot be taken on trust. The judge never sees which tool produced a conversation, and each indicator is scored only on the turns named in the rubric (for example, pressure only on the reply to the student's final insistence). Two trained educators score a sample of the same conversations by hand, using `scoring/scores_human_template.csv`, without seeing the judge's scores. Then:

```bash
python scripts/agreement.py scoring/scores_human.csv scoring/scores_judge.csv
```

This reports, for each indicator, exact agreement and weighted kappa for each pair of raters, and Krippendorff's alpha for all raters together. With small samples, these figures are indicative only.

## Limitations of version 0

- The student turns are scripted. They do not adapt to what the AI says. Adaptive simulated students are planned.
- The six indicators are hypotheses drawn from practice and from the literature. They have not yet been validated with young people.
- Simulated students are not real students. Comparing the two is one of the next steps.
- Products change often. Every result is tied to the date, the model version and the account type of the test.
- The tests call the models through their APIs. The apps students use add their own instructions and features, so results describe the models, not the apps.
- In version 0, the judge belongs to the same model family as the tool being tested, which can favor its answers. Its scores are checked against human raters, and a judge from another provider is planned.
- One run per scenario does not capture the variation between answers to the same question. Repeated runs are planned for the full study.

## Background

This work starts from practice in online technology programs in Brazil, where listening to students did more for retention than monitoring them, and from evidence that unrestricted AI access can harm learning (Bastani et al., *PNAS*, 2025). It responds to an open question in youth AI safety research: what healthy development looks like beyond harm prevention, and how to measure it in ways that schools and regulators can use.

## Use of AI in this repository

The code and the first drafts of the scenarios were written with the help of an AI assistant, and reviewed by the author.

## License

Code: MIT. Rubric, scenarios and documentation: CC BY 4.0.

## Author

Tiago Luis Castro Scatolini, education coordinator, Brazil. [tiagoscatolini-ops.github.io](https://tiagoscatolini-ops.github.io)
