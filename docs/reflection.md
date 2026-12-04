# Reflection

**Kristal Dule** · Individual AI Project

## Part 1: What I did, how, and why

I have been playing competitive tennis since I was eleven years old. I am a member of the Albanian national tennis team and received a tennis scholarship in the United States. My research question therefore comes directly from my experience on court: does momentum, defined through recent points won, improve the prediction of the set winner once the current score is known?

Before the autonomous and fresh-session runs, I established the hypothesis that momentum would provide additional predictive information, using Delta (the Brier score of M1 minus that of M0, where a lower Brier score is better) as the evaluation criterion. A non-negative Delta would not support the hypothesis.

The plan specified match-grouped cross-validation and excluded the first five points of each match because the five-point window was not yet available. Following the professor's feedback, I identified limitations in representing scores through numerical differences and requested categorical score states, absolute game counts, and tie-break variables. The agent then implemented the plan.

The results did not support my hypothesis: Delta was approximately +0.00003 in the corrected guided run, and the 95% bootstrap interval included zero in all three runs. Although limited to 31 matches from a single dataset, the analysis suggests that the feeling of momentum experienced on court does not necessarily translate into additional predictive value. In a sense, my experience on court turned out to be closer to the data than the hypothesis I had written down.

## Part 2: What went wrong and why

The main error occurred during inner cross-validation. Reading the fitting script, I noticed that the training and validation masks were inverted. Each point received two predictions, one of which was overwritten, resulting in an incorrect selection procedure for the regularization parameter C.

All 46 automated checks passed because they verified prediction completeness but not the number of predictions per point. The agent checked that the procedure looked correct, not that it did what the plan required. I drafted a correction and asked ChatGPT Edu to review it. It rewrote the script and added 80 checks and additional verification scripts, going beyond my original request.

After rerunning the analysis, M0's Brier score improved from 0.21540 to 0.21436, while Delta changed from approximately +0.00001 to +0.00003. The conclusion remained unchanged, but without manual verification, I would have submitted methodologically incorrect results.

Another issue was OpenCode switching from GLM-5.3-Flash to Big Pickle, making model attribution uncertain. The fresh-session run using DeepSeek reproduced the corrected results, although this does not exclude errors shared by both implementations.

## Part 3: What I learned and what I would do differently

My main lesson is that delegating execution does not mean delegating verification. Next time, I would define explicit checks for each methodological requirement and update AGENTS.md after identifying errors. For example, every point must receive exactly one prediction during inner cross-validation.

Independently recalculating the Brier score in Excel and examining the fitting script were particularly valuable. I would also define the scope of AI requests more precisely, inspect generated files individually, verify model configurations, and check earlier whether all planned manual validations have been completed.

One practice I would retain is establishing the hypothesis and evaluation criterion before seeing the results. This allowed me to interpret the findings without retrospectively adjusting my expectations, even when they did not support my original hypothesis.