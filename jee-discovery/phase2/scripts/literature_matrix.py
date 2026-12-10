"""Build the evidence matrix from verified metadata and explicit reading notes."""
from pathlib import Path
import csv,html,json,re
ROOT=Path(__file__).resolve().parents[1]
notes=json.loads((ROOT.parent/"outputs/literature-metadata.json").read_text())
refs=list(csv.DictReader((ROOT/"tables/literature-references.csv").open()))

# IDs follow the stable order of the first-phase metadata. One gap per work.
legacy=[
("Judgment","D/E","Separate a decision about the quality of a specific artifact from an endpoint."),
("Feedback production","A/D","A student may compare output with their own work while giving feedback; look for distinct artifacts and an articulated criterion."),
("Computing education","B/D","Outside scheduled peer review the eligible queue and assignment rule must be observed."),
("Review expertise","D/E","Technical and interpersonal competencies make a single text score inadequate."),
("Computing education","A","Reconsideration of one's own submission is a different direction from later evaluating another author."),
("Engineering feedback","D","Rater role and task matter; pair similar tasks and blind ratings to seniority."),
("Workplace affordance","B","An action-only archive cannot distinguish an unoffered task from a choice to pass."),
("Cognitive apprenticeship","A/D","Compare public artifact traces with discourse that exposes the reasoning behind a move."),
("Situated participation","B/C","Official titles cannot supply the missing enacted relationship."),
("Engineering participation","B/E","Direction and enactment are already distinguished in JEE; test the effect of trace collection."),
("Engineering discourse","D","Substantive justification requires judging an utterance in the context of an engineering problem."),
("Situated team practice","B/C","Local norms affect what is possible; use within-site checks and prospective accounts."),
("Professional formation","C/D","Do not infer preparedness from first review timing."),
("Professional identity","C","Trace participation lacks the participant's account of recognition and identity."),
("Inclusion","B/C","Private experience and inclusion cannot be inferred from observed public silence."),
("GSoC PRs","A/B/E","Sampling intern-authored changes provides rich incoming evidence, with a different denominator for reviewing others."),
("OpenMent","A/C/E","Role-attributed text is an addressable corpus; possible overlapping sources cannot serve as independent confirmation."),
("GSoC engagement","B/C","Prior interview-based theory already addresses engagement. Trace work must contribute a different measurement or mechanism."),
("GSoC motivation","B/C","Returning and taking on evaluation are distinct outcomes; examine continued work separately."),
("GSoC mentors","B/C","A verified mentor report has a different warrant from a nonbot account on a PR."),
("Newcomer mentoring","B/C","Task selection and completion are already contextualized; a public issue is not an invitation."),
("OSS mentors","B","Feasible choices depend on assignment, time and trust. A project list cannot measure access."),
("Modern review","A/D/E","Treat knowledge sharing as a reported goal and possible mechanism; test actual performance separately."),
("Newcomer PRs","B/E","The unit is a change authored by a newcomer; this publication explicitly distinguishes directions."),
("OSS role trajectories","C/E","Observed role changes and blended activity are already known; a universal ladder would add little."),
("Attribution","B/E","Missing activity is established. Estimate losses on the exact same dated people and repositories."),
("Invisible work","B/E","Survey findings on invisible labor cannot calibrate how many invitations the collection missed."),
("GitHub validity","B/E","Build an internal test where a second collection can recover omissions in the first."),
("Trace validity","D/E","Specify the interpretation and the evidence that could overturn it before scoring texts."),
("Learning analytics","E","Validation requires more than predictive association or a similar name for a construct."),
("Computing teams","B/E","Self/peer reports and multiple channels permit convergence tests unavailable here.")]
new=[
("Judgment measurement","D/E","Luo and colleagues developed an engineering-student instrument for judging intercultural competence. It addresses a specified judgment target and validates score use within that domain.","An engineering label cannot validate a different target. Test ratings against decisions on code with known constraints."),
("Judgment interventions","D","A scoping review mapped 38 studies from 2011–2025. It synthesizes pedagogical approaches and the forms of evidence used for evaluative judgment.","Simple longitudinal text change cannot stand in for a validated intervention outcome."),
("Feedback literacy","A/C","Carless and Boud develop four capacities around valuing feedback, making judgments, managing affect, and acting. This is a conceptual framework.","Responses and later comments can show overt action. Affect and appreciation require another source."),
("Feedback recipience","A/C","Winstone and colleagues synthesize learner engagement processes and interventions. Active use of feedback involves more than receiving information.","Code a linked decision or adaptation. A timestamp does not establish engagement."),
("Feedback interventions","A/D","Little and colleagues reviewed interventions designed to develop feedback literacy and how studies judged improvement.","Specify whose literacy and which behavior. Independent performance is missing here."),
("Feedback and transfer","A/D","Yu and Schunn used a naturalistic peer-feedback dataset to compare giving and receiving in relation to performance and transfer tasks; benefits depended on the activity and outcome.","Neither the benefit of producing feedback nor distinguishing its two sides is novel. Our possible contrast is later evaluation of a different authentic implementation."),
("Learning transfer","A","Barnett and Ceci distinguish dimensions of knowledge and transfer context and show why transfer distances vary by the test.","Changing PRs is one change in context. Require independent evidence of the same underlying principle."),
("Noticing and transfer","A/D","Chase and colleagues tested noticing during engineering activity and on separate transfer problems using contrasting cases.","Include matched opportunities with irrelevant surface similarities and judge correct detection on a new problem."),
("Technical knowledge transfer","A","Caulo and colleagues examined 728 developers across 4,981 repositories. Their contribution-quality proxies did not capture a positive transfer benefit from code review.","A repository study of transfer is prior art. Prediction here concerns recognition on another artifact rather than subsequent PR acceptance or language about commits."),
("Computing apprenticeship","A/C","Shah and Soosai Raj reviewed which cognitive-apprenticeship methods computing studies invoked and how deeply the framework was used.","Identify who models reasoning, what is articulated and when help changes, before invoking coaching."),
("STEM apprenticeship","C/D","Minshew and colleagues' qualitative review of STEM graduate education found uneven use of apprenticeship principles, including limited use of reflection/articulation in the examined work.","There is no general requirement that every placement follow all stages; verify support and changes in task responsibility."),
("Situated learning","B/C","Lave and Wenger's case-based account treats access to legitimate participation in a practice as central to becoming a member.","Receiving a role label is insufficient; legitimate access and recognition need participant or community evidence."),
("Workplace learning","B/C","Fuller and Unwin compared workplace apprenticeship environments and described expansive and restrictive opportunities to participate.","Patterns of participation can reflect workplace design; test an independently observed offer before attributing constraints."),
("Engineering work-study","B","Chue and Billett interviewed 52 engineering work-study alumni. Routine and novel assignments, challenge and integration shaped reported learning opportunities.","Workplace opportunity in engineering is already established. A new trace study can test whether supposedly absent opportunities are observable."),
("Scaffolding","C/D","Van de Pol and colleagues distinguish contingent support, fading and transfer of responsibility in a review of scaffolding research.","A decline in recorded comments while tasks change cannot identify fading."),
("Tutoring","C/D","Wood, Bruner and Ross studied task-specific tutoring and how tutors enable performance on elements beyond learners' current unaided activity.","Measure the support provided and performance on comparable tasks before claiming independence."),
("Engineering coaching","C/D","Pembridge and Paretti characterized capstone teaching practices with a functional taxonomy.","Teaching and scaffolding have observable functions beyond frequency. Classify the instructional move and learner’s task if available."),
("Engineering identity","C","Stevens and colleagues distinguish disciplinary knowledge, identification and navigation in becoming an engineer.","The archive shows a slice of participation. Self-identification and recognition remain unobserved."),
("Engineering expertise","D","Atman and colleagues compared students and practicing engineers solving a common design task with verbal process evidence.","Expertise comparisons need a common task or a justified difficulty scale and external criterion."),
("Review cognition","A/D","Gullstrand Heander and colleagues used a think-aloud multiple-case design, 10 developers and 34 reviews, to model the questions behind review decisions.","Much of judgment occurs before the public comment. Elicit decisions or inspect code with an expert panel."),
("Opportunity to learn","B/E","McDonnell traced opportunity to learn from an instrument for comparing instruction to a policy concept and discussed its measurement and use.","The general distinction between opportunity and output predates digital platforms. Define the occasion for this engineering practice."),
("Engineering practice opportunities","B/E","Holloway and colleagues tested a professional practice opportunity instrument with engineering PhD students in two administrations (236 and 215). Factor analyses supported five factors and a higher-order opportunity factor.","Strong novelty counterexample. The distinct question is when records corroborate or miss a particular, time-stamped occasion."),
("Professional skills opportunities","B/E","Holloway and colleagues evaluated the PSO with 1,592 undergraduates at 13 institutions. Four skill areas supported their proposed interpretation; the ethics factor required revision.","Use a participant report as a convergent perspective. This study already measures opportunity rather than skill gain."),
("Open-source socialization","B/C","Ducheneaut followed socialization in the Python community using relational, technical and interaction evidence. Trajectories depended on work and relationships.","A transition count alone adds little. Sample negative trajectories and ask what made role changes possible."),
("Review usefulness","D/E","Bosu, Greiler and Bird developed an empirically informed usefulness classifier and studied experience and review feedback at Microsoft.","Quality/experience was already studied. Usefulness to an author and correctness of a judgment need separate criteria."),
("Longitudinal review feedback","C/D","Wen, Lamothe and McIntosh studied 248,695 comments in 39,249 Dell EMC reviews and replicated on OpenStack Nova. Community trends did not straightforwardly reproduce individual trajectories.","Compare within-person work under similar task exposure and avoid ecological inference."),
("Reviewer invitations","B","Ruangwan and colleagues modeled decisions by invited reviewers using recorded invitations across three code-review communities. Ignored invitations were observable.","The offer versus response distinction already exists in software engineering. Archived text lacks this denominator."),
("Patch participation","B","Thongtanunam and colleagues examined 196,712 reviews across Android, Qt and OpenStack, predicting patches that attract few reviewers/discussion or slow feedback.","Patch-level attention is a different estimand from offers available to an individual during a placement."),
("Cognitive apprenticeship","A/C","Collins, Brown and Newman describe modeling, coaching, scaffolding, articulation, reflection and exploration in situated work.","A feedback trail is a possible observation of coaching only if the instructional functions are independently established."),
("Newcomer trajectories","B/C","Ouf and Guizani compared 2,001 event-based and 2,001 organic contributors across 330 projects, including GSoC among several event types. This is a 2026 preprint.","Matched entry and retention trajectories are already under study. Neither event membership nor first recorded review establishes entry into the profession.")]
def slim(t):
    return " ".join(html.unescape(re.sub(r"<[^>]+>","",t)).split()).strip(" *")
if __name__=="__main__":
    assert len(legacy)==len(notes)==31 and len(new)==len(refs)-len(notes)
    head="""# Literature evidence matrix

This is a targeted interdisciplinary review through 11 December 2026 (Korea time). It includes foundational work, direct engineering-education measures, contrary results and the closest code-review datasets. The table links every included work to a feasible question or a reason to reject one. Bibliographic dates in the machine table follow Crossref publication dates, sometimes earlier than the journal issue. Full chapters and accessible article sections, publisher abstracts, institutional copies and the archived phase-one reading notes have different depths. Abstract-level findings are bounded to what the abstract reports. Bibliographic verification establishes the identity of a work, not its methodological quality.

We searched public scholarly and web indexes, Wiley/JEE, publisher DOI pages, ACM/IEEE records, author manuscripts, institutional repositories and arXiv. Searches paired theory or a competing explanation with a concrete population, task and observable outcome. Representative strings included “engineering professional practice opportunities instrument”, “professional skills opportunities validity”, “evaluative judgement engineering instrument”, “peer feedback performance transfer”, “noticing engineering transfer”, “feedback recipient to reviewer code review”, “reviewer invitation decision”, “review feedback evolve individual”, “newcomer author reviewer trajectories”, “Google Summer of Code feedback received reviews provided”, and “OpenMent mentor mentee data”. We examined bibliographies and alternate titles of the closest studies, including journal-first versions. We included work that specified a mechanism, tested a related measurement, supplied a competing dataset or could defeat originality. Generic keyword hits and software recommendations were excluded. This search is purposive, single-reviewer and English-language. There is no exhaustive coverage or inter-screener reliability claim. The local 31-work reading record supplied the starting set, and the extension added 30 works. [Bibliographic records](tables/literature-references.csv)

**Directions.** A concerns reuse of engineering principles, B occasions and uptake, C changes in participation, D quality of judgment, and E validity of indicators.

## Foundational, empirical and contrary evidence

| Construct | Evidence from the work and scope | Gap or implication for the candidate | Verified reference |
|---|---|---|---|"""
    lines=[head]
    mat=[]
    for i,r in enumerate(refs):
        if i<len(notes):
            construct,direction,gap=legacy[i]
            evidence=notes[i]["note"]
        else:construct,direction,evidence,gap=new[i-len(notes)]
        title=slim(r["title"])
        person=r["authors"].split(",")[0].title() if r["authors"].split(",")[0].isupper() else r["authors"].split(",")[0]
        authors=r["authors"].split(", ")
        label=person+(" et al." if len(authors)>2 else (" & "+authors[-1] if len(authors)==2 else ""))+" ("+str(r["year"])+"). "+title
        lines.append(f"| {construct} | {evidence} | **{direction}** · {gap} | [{label}]({r['link']}) |")
        mat.append(dict(construct=construct,directions=direction,evidence=evidence,gap=gap,reference=label,link=r["link"]))
    lines+=["","## What survives the counterevidence","","The educational construct of opportunity, the distinction between an invitation and a response, learning from giving feedback, heterogeneity in newcomer trajectories and experience-related differences in review comments all have direct precedents. The narrower candidate contribution is a test of **how a placement evaluator’s collection choices change the visibility of opportunities and enacted evaluative work for the same people**. The archive supports a measured change in recorded actions and a small recovery of missed requests. Whether these records measure authentic access and whether acting predicts judgment remain separate empirical questions. [Opportunity measure](https://doi.org/10.1002/jee.70086) · [Recorded invitations](https://doi.org/10.1007/s10664-018-9646-1) · [Code-review transfer](https://doi.org/10.1145/3387904.3389270) · [Novelty audit](NOVELTY-AUDIT.md)"]
    (ROOT/"LITERATURE-EVIDENCE-MATRIX.md").write_text("\n".join(lines)+"\n")
    with (ROOT/"tables/literature-evidence.csv").open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(mat[0]));w.writeheader();w.writerows(mat)
