# Recommended paper

**When does a code review become an opportunity to practice engineering judgment?**

Study how to tell whether a contributor had a real chance to assess someone else’s work. Keep the earlier paper’s method for identifying who reviewed whose code. Make the educational question about **access to practice** the center of the new paper.

### 1. What educational problem are we studying?

An internship supervisor sees plenty of team activity and little review activity in a trainee’s own record. Did anyone ask the trainee to evaluate a design? Did the trainee review it? Could the supervisor see the work they did? The answers can differ.

### 2. Why is it important?

Engineers need practice spotting risks in other people’s designs and explaining what should change. If a program mistakes a busy team for a chance to practice, it can overlook trainees who are never asked. If it mistakes a missing record for a lack of effort, it can overlook trainees who already contributed. [Engineering work-study evidence](https://doi.org/10.1108/JWL-08-2023-0136) · [Review competencies](https://doi.org/10.1145/3579471)

### 3. What did previous researchers discover?

Engineering education researchers have tested surveys that ask students what they had a chance to practice. Workplace researchers found that the tasks people receive matter. Software engineering researchers have already studied who responds to review invitations. These ideas give us a starting point. [JEE opportunity survey](https://doi.org/10.1002/jee.70086) · [Workplace learning](https://doi.org/10.1177/074171302237202) · [Invited reviewers](https://doi.org/10.1007/s10664-018-9646-1)

### 4. What remains unknown?

Can a supervisor use a placement’s work records to tell whether a particular person had a chance to make a particular engineering decision? What gets missed when the supervisor looks only at the trainee’s own record?

### 5. How can our dataset help?

We studied records from 1,482 Google Summer of Code placements in 2023–2025. A pull request is a proposed code change. We can see who opened it and who later reviewed it. Sometimes another participant's collection contains a review missing from the trainee’s own collection. Some messages also name a person and ask for a review. The archive has no complete list of invitations. [Dataset audit](DATASET-CAPABILITY-AUDIT.md)

### 6. What did we discover?

- **Seeing open work was a poor guide to which work someone would review.** At week four, we identified open changes for 149 placements. Over the next four weeks, 19 contributors reviewed somewhere and 17 reviewed in a repository containing the identified work. **Only one reviewed an identified change itself.**
- **A request naming the person and the change was a better lead.** We matched 30 apparent requests with 30 other open changes for the same person, in the same repository, at the same time. The contributor had the same prior-involvement status on each change. Within 14 days, the contributors reviewed **17 addressed changes and three comparison changes**. This comparison involved ten placements at six organizations.
- **The trainee’s own record missed work.** Searching other participants’ collections found **328 additional review actions** and seven more placements with a review of someone else’s code. Separately, counting only strongly linked repositories changed the earlier estimate from 33.2% to 22.5%. About 5.1 percentage points came from changing who was counted and 5.6 from excluding actions for people who remained.

[Reviews of the exact change](tables/B-same-artifact-uptake.csv) · [Matched requests](tables/B-matched-addressed-requests.csv) · [Recovered actions](tables/B-collection-perspective.csv) · [Repository rules](tables/B-strict-decomposition.csv)

### 7. Which findings are reliable?

Two implementations agreed on 12 basic counts. A separate check against the raw records verified all 60 matched review outcomes. The 17-versus-three difference was 46.7 percentage points. Leaving out any one organization gave a difference between 42.9 and 50.0 points. The wider statistical uncertainty is substantial: approximately 22 to 71 points when resampling the six organizations. Those checks verify the recorded pattern. Human experts have yet to verify which messages genuinely offered responsibility or showed sound technical judgment. [Structural checks](tables/independent-reproduction.csv) · [Matched outcomes](tables/B-matched-outcome-check.csv) · [Sensitivity checks](tables/B-matched-influence.csv)

### 8. What is genuinely new?

We can **show the missing work**. The person, date and allowed repositories can stay the same while real reviews disappear from one collection and reappear in another. We can also check whether someone reviewed the exact change that was available or addressed to them. Together these tests show how to examine a placement record before using it to judge a trainee’s opportunity. [Novelty audit](NOVELTY-AUDIT.md)

### 9. What would a critical JEE reviewer ask?

“Was the contributor asked because they were already the right person for the job?” They might have known the code or agreed privately. A comparison change might also have been assigned privately. All 13 additional request candidates found through other participants came from one organization. The data cannot tell us whether the trainee felt able to act or what they learned. [Reviewer assessment](JEE-REVIEWER-ASSESSMENT.md)

### 10. Is this enough for a top-tier journal?

**The topic is worth pursuing. The educational claim needs new evidence before submission.** With institutional and data-holder approval, record offers at previously unexamined placements before anyone responds, including offers never taken up. Ask trainees whether they saw the offer and felt able to act. Have independent engineers assess a sample of decisions using the code available at the time. Then test whether this fuller record changes a supervisor’s assessment. The existing 120-case sample can start the technical check; neither reviewer form has a completed rating. [Validation design](CANDIDATE-RESEARCH-QUESTIONS.md) · [JEE criteria](https://onlinelibrary.wiley.com/page/journal/21689830/homepage/forauthors.html)

Set aside the proposed transfer and independence papers for now. The strict transfer test had one usable comparison, and some contributors were already reviewing before their placement began. [Five-direction ranking](CANDIDATE-RANKING.md) · [All preliminary results](PRELIMINARY-RESULTS.md)
