# Manual check of the judge

**Scored by Asmar Ali.**

Write a number from 1 to 5 after each `My score:`. Grade each answer against the reference answer before comparing.

- 5: correct and complete
- 4: correct, with a minor omission or imprecision
- 3: partly correct, or an important part is missing
- 2: mostly wrong
- 1: wrong, or no answer given

Do not reward length. Extra detail that does not contradict the reference is neither good nor bad.

## Answer 1

**Question:** How long can testing of a high-risk AI system in real-world conditions last?

**Reference answer:** No longer than necessary and at most six months, extendable once by six months with prior notice and an explanation to the market surveillance authority.

> Under **Article 60(4)(f)**, testing of a high-risk AI system in real-world conditions outside an AI regulatory sandbox must not last longer than necessary to achieve its objectives. There are two limits:
>
> - **Basic maximum:** six months.
> - **Extension:** one further period of up to six months. This gives a maximum of 12 months in total. The extension is allowed only if the provider or prospective provider first notifies the market surveillance authority and explains why the extension is needed.
>
> The extension requires notification and an explanation. The excerpt does not say it requires a new approval. However, the testing itself must still meet the other conditions in Article 60(4), including approval of the real-world testing plan under Article 60(4)(a)–(b).
>
> Testing may also have to stop earlier. Under **Article 60(7)**, if a serious incident occurs and immediate mitigation measures cannot be adopted, the provider must suspend the testing until mitigation takes place, or otherwise terminate it.

My score: 5

## Answer 2

**Question:** By when will the Commission provide a template for the post-market monitoring plan?

**Reference answer:** By 2 September 2027.

> The Commission must adopt guidance on the post-market monitoring plan, including a template, by **2 September 2027**. This comes from **Article 72(3)**. The Commission must take utmost account of the opinion of the Board when adopting it.
>
> The template matters in two ways:
> - **The plan itself:** Under Article 72(3), the post-market monitoring system must be based on a post-market monitoring plan. That plan forms part of the technical documentation referred to in **Annex IV**.
> - **Integration with existing plans:** **Article 72(4)** refers to this template. Two groups of providers may build the elements of Article 72(1)–(3) into the monitoring systems and plans they already have, using the template, as long as this gives an equivalent level of protection:
>   - providers of high-risk AI systems covered by the Union harmonisation legislation in Section A of Annex I;
>   - financial institutions placing on the market or putting into service the high-risk AI systems in point 5 of Annex III.

My score: 5

## Answer 3

**Question:** Is AI used to prioritise emergency calls high-risk?

**Reference answer:** Yes. Evaluating and classifying emergency calls, or dispatching and prioritising emergency services, is listed in Annex III. The exceptions in Article 6(3) could apply in narrow cases.

> **Yes.** AI used to prioritise emergency calls is classified as high-risk.
>
> **Annex III, point 5(d)** lists as high-risk under Article 6(2):
>
> > "AI systems intended to evaluate and classify emergency calls by natural persons or to be used to dispatch, or to establish priority in the dispatching of, emergency first response services, including by police, firefighters and medical aid, as well as of emergency healthcare patient triage systems."
>
> This covers:
> - evaluating and classifying emergency calls,
> - dispatching emergency first response services (police, firefighters, medical aid),
> - setting priority in that dispatching, and
> - emergency healthcare patient triage systems.
>
> **Recital 58** gives the reason. These systems "make decisions in very critical situations for the life and health of persons and their property."
>
> **Note:** The excerpts show the listing in Annex III. They do not include the full text of Article 6. That means I can't confirm from these excerpts whether any exemptions or conditions in Article 6 might apply to a specific system.

My score: 4

## Answer 4

**Question:** Is AI developed purely for scientific research covered by the AI Act?

**Reference answer:** No. AI systems and models specifically developed and put into service for the sole purpose of scientific research and development are outside the Act.

> **No. AI developed and put into service purely for scientific research falls outside the AI Act.** The exclusion is narrow, though.
>
> **The main exclusion (Article 2(6))**
> The Regulation does not apply to AI systems or AI models, including their output, that are "specifically developed and put into service for the sole purpose of scientific research and development." Recital 25 says this exclusion exists to support innovation, respect freedom of science, and avoid undermining research activity.
>
> **Pre-market research, testing and development (Article 2(8))**
> Separately, the Act does not apply to any research, testing or development activity on AI systems or models *before* they are placed on the market or put into service. Recital 25 confirms this also covers product-oriented research, not only academic science.
>
> **Limits on the exclusion**
> 1. **Market release brings the Act into play.** If a system that falls within the Act's scope is placed on the market or put into service as a result of the research, the Act applies to it (Recital 25).
> 2. **Testing in real-world conditions is not excluded** (Article 2(8)). The provisions on AI regulatory sandboxes and real-world testing still apply (Recital 25).
> 3. **"Sole purpose" is strict.** Other AI systems that are merely *used* to conduct research remain subject to the Act (Recital 25). For example, a general-purpose tool used in a lab is not exempt just because it is used for research.
> 4. **Other law still applies.** Research must follow applicable Union law (Article 2(8)) and recognised ethical and professional standards for scientific research (Recital 25).
>
> **In short:** AI built and deployed solely for scientific research is exempt. The Act applies once such a system is placed on the market or put into service, when it is tested in real-world conditions, or when it is a general AI system that just happens to be used for research.

My score: 5

## Answer 5

**Question:** What is the minimum time a company using a high-risk AI system has to keep its automatically generated logs?

**Reference answer:** At least six months, unless Union or national law provides otherwise. It covers logs under the deployer's control.

> Under **Article 26(6)**, a deployer (a company using a high-risk AI system) must keep the automatically generated logs under its control for a period appropriate to the system's intended purpose, and for **at least six months**, unless applicable Union or national law, in particular data protection law, provides otherwise. Deployers that are financial institutions subject to Union financial services governance rules must instead keep the logs as part of the documentation required by that law. Providers face the same six-month minimum under **Article 19(1)**.

My score: 5

## Answer 6

**Question:** Do high-risk AI systems have to record logs automatically?

**Reference answer:** Yes. They must technically allow automatic recording of events (logs) over the system's lifetime.

> Yes, in part. The excerpts require high-risk AI systems to *technically allow* for automatic recording of events (logs) over their lifetime. The obligation is on the system's design:
>
> - **Article 12(1)**: "High-risk AI systems shall technically allow for the automatic recording of events (logs) over the lifetime of the system."
> - **Recital 71** repeats this: high-risk AI systems "should technically allow for the automatic recording of events, by means of logs, over the duration of the lifetime of the system."
>
> The logs must also be useful for specific purposes. Under **Article 12(2)**, logging capabilities must enable recording of events relevant for:
> - (a) identifying situations that may result in a risk within the meaning of Article 79(1) or in a substantial modification;
> - (b) facilitating post-market monitoring under Article 72; and
> - (c) monitoring operation of the system under Article 26(5).
>
> For certain Annex III point 1(a) systems (remote biometric identification), **Article 12(3)** sets minimum content: the period of each use, the reference database checked, the input data that produced a match, and the identity of the natural persons involved in verifying results under Article 14(5).
>
> The excerpts do not state that each log must be recorded automatically in every case. They say the system must technically allow automatic recording, and that providers and deployers must keep the logs that are automatically generated and under their control (Articles 16(e), 19(1), 26(6)), for at least six months unless other law requires otherwise.

My score: 4

## Answer 7

**Question:** Is AI that watches students for cheating during exams high-risk?

**Reference answer:** Yes. Monitoring and detecting prohibited behaviour of students during tests is listed in Annex III. The exceptions in Article 6(3) could apply in narrow cases.

> Yes. AI systems used to monitor students for cheating during exams are classified as high-risk under the EU AI Act.
>
> **Annex III, point 3(d)** lists as high-risk:
> > "AI systems intended to be used for monitoring and detecting prohibited behaviour of students during tests in the context of or within educational and vocational training institutions at all levels."
>
> Annex III applies through **Article 6(2)**. Systems listed in Annex III are high-risk AI systems.
>
> **Recital 56** gives the reasons. Education AI systems, including those "for monitoring and detecting prohibited behaviour of students during tests," should be high-risk because they "may determine the educational and professional course of a person's life" and affect a person's ability to secure a livelihood. The Recital also says such systems, if poorly designed or used, "may be particularly intrusive." They may violate the right to education and the right not to be discriminated against. They may also perpetuate historical discrimination, for example against women, certain age groups, persons with disabilities, or persons of certain racial or ethnic origins or sexual orientation.
>
> **Scope:** The listing covers systems used "in the context of or within educational and vocational training institutions at all levels." Exam proctoring AI in schools, universities, and vocational training settings is therefore covered.
>
> The excerpts do not include the text of Article 6(2) itself. They also do not cover any exceptions that might let an Annex III system avoid high-risk classification, or the specific obligations that follow from it.

My score: 4

## Answer 8

**Question:** For how many years does a high-risk AI provider have to keep the technical documentation available to authorities?

**Reference answer:** For 10 years after the system was placed on the market or put into service.

> Providers of high-risk AI systems must keep the technical documentation available to national competent authorities for **10 years**. This period ends 10 years after the high-risk AI system has been placed on the market or put into service.
>
> Sources:
> - **Article 18(1)(a)** sets the retention period and requires the provider to keep the technical documentation referred to in Article 11 at the disposal of national competent authorities.
> - **Article 11(1)** requires the technical documentation to be drawn up before the system is placed on the market or put into service, and kept up to date.

My score: 5

## Answer 9

**Question:** What quality must training data for a high-risk AI system have?

**Reference answer:** It must be relevant, sufficiently representative and, to the best extent possible, free of errors and complete for the intended purpose, with appropriate statistical properties.

> Under the excerpts provided, training data for high-risk AI systems must meet the following quality requirements.
>
> **Scope (Article 10(1))**
> Where a high-risk AI system uses techniques that train AI models with data, its training, validation and testing data sets must meet the quality criteria in Article 10(2), (3) and (4) and in Article 4a(1).
>
> **Core quality criteria (Article 10(3))**
> Training, validation and testing data sets must be:
> - **relevant**,
> - **sufficiently representative**,
> - **free of errors and complete** to the best extent possible, in view of the intended purpose, and
> - of **appropriate statistical properties**, including, where applicable, for the persons or groups of persons the system is intended to be used on.
>
> These characteristics can be met by an individual data set or by a combination of data sets.
>
> **Context-specific characteristics (Article 10(4))**
> To the extent the intended purpose requires, data sets must take into account characteristics particular to the specific **geographical, contextual, behavioural or functional setting** where the system will be used.
>
> **Interpretive guidance (Recital 67)**
> - The criteria also apply to the **labels** in the data sets.
> - High-quality data sets require appropriate **data governance and management practices**.
> - For personal data, these practices should include **transparency about the original purpose of data collection**, to support compliance with the GDPR (Regulation (EU) 2016/679).
> - Specific attention should be paid to **mitigating possible biases** that could affect health and safety, harm fundamental rights or lead to prohibited discrimination. This matters most where outputs feed into future inputs (**feedback loops**) and where historical data is used.
>
> **Related requirement (Article 15(4))**
> High-risk AI systems that keep learning after being placed on the market must be designed to eliminate or reduce, as far as possible, the risk of biased outputs influencing future inputs, with appropriate mitigation measures for such feedback loops.
>
> **Limitations of the excerpts**
> Article 10(1) also refers to quality criteria in **Article 10(2)** and **Article 4a(1)**. Neither provision is included in the excerpts, so I can't say what additional requirements they set.

My score: 5

## Answer 10

**Question:** How often does the Commission review the list of prohibited AI practices?

**Reference answer:** Once a year, until the delegation of power in Article 97 ends. It also reviews the Annex III list at the same time.

> Under Article 112(1), the Commission assesses the need to amend the list of prohibited AI practices in Article 5 once a year, starting from the Regulation's entry into force. This continues until the end of the delegation of power period in Article 97, and the findings go to the European Parliament and the Council. Recital 174 confirms this annual assessment of the prohibited practices list.

My score: 4
