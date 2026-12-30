# Market assessment: is a principal-independent research harness worth building?

Status: strategic assessment, 2026-12-30. Market claims are marked `[INFERENCE]`
unless they are direct statements about this repository. Parent: #109.

## Verdict

Yes, I think there's a commercially viable product here. But I would not position
it as another MLOps platform. I would position it as a **research and continuous
improvement platform for organisations building specialised AI models and
capabilities.**

The former is already a competitive market. The latter is a broader problem that
existing products address in fragments.

## Where the opportunity exists

Most AI infrastructure companies are solving individual stages of the development
lifecycle.

| Market segment | Established competitors | Competitive intensity [INFERENCE] |
|---|---|---|
| Experiment tracking | W&B, MLflow, Comet | Very high |
| Model hosting and inference | Hugging Face, Fireworks, Together AI | Very high |
| Training infrastructure | Modal, RunPod, CoreWeave | Very high |
| LLM evaluation | Braintrust, Langfuse, Arize | High |
| Data management | Scale AI, Label Studio, DagsHub | High |
| AI governance | IBM watsonx.governance, Credo AI, ModelOp | High |
| Autonomous scientific research | Edison Scientific, FutureHouse, Sakana AI | Emerging |
| Continuous domain-specific model improvement | Fragmented across multiple platforms | Emerging |
| Cross-domain research reuse and controlled knowledge transfer | No obvious dominant end-to-end offering identified | Early |

**The opportunity is in connecting the research lifecycle to the model
improvement lifecycle.**

Existing products are increasingly capable of tracking experiments, versioning
datasets, evaluating outputs, deploying models and enforcing governance policies.
Competing feature-for-feature against them would be expensive and unlikely to
produce a durable advantage. The more interesting product determines **what an
organisation should investigate, what it should change, whether the change
worked, and what it learned in the process.**

```mermaid
flowchart TD
    A[Domain objectives] --> B[Research questions]
    B --> C[Evidence acquisition]
    C --> D[Knowledge and findings]
    D --> E[Capability gap identification]
    E --> F{Best intervention?}

    F --> G[Better data]
    F --> H[Retrieval]
    F --> I[Fine-tuning]
    F --> J[Tools and agents]
    F --> K[Change foundation model]

    G & H & I & J & K --> L[Controlled experiments]
    L --> M[Independent evaluation]
    M --> N{Demonstrable improvement?}

    N -->|Yes| O[Controlled adoption]
    N -->|No| P[Retained negative findings]
    N -->|Uncertain| B

    O --> Q[Institutional knowledge]
    P --> Q
    Q --> B
    Q --> R[Approved cross-domain learning]
```

The most commercially interesting feature isn't the training machinery. It's the
**accumulation of institutional research intelligence**.

Imagine a company that has spent two years developing a specialised model. The
platform should be able to answer:

- Why was this foundation model selected?
- Which research findings influenced its training data?
- Which datasets actually improved its capabilities?
- Which experiments failed, and why?
- Would retrieval outperform fine-tuning for this particular capability?
- Has an improvement introduced regressions elsewhere?
- Could another department benefit from this discovery without receiving
  confidential data?
- What would it cost to materially improve the model again?

Those answers currently tend to be distributed across notebooks, GitHub issues,
internal documentation, experiment trackers, Slack conversations and the
memories of individual engineers. Reconstructing them becomes increasingly
expensive as models, datasets, teams and research programmes multiply.

## What makes this harness different

1. **Research intelligence first.** The harness is built around research
   questions, findings, decisions, corrections and controlled intervention
   selection, not just experiment logs.
2. **Intervention-independent.** It can determine when not to train a model and
   when retrieval, tools, structured context or a different foundation model is
   a better intervention.
3. **Principal-independent.** The core can be reused across unrelated domains
   without transferring protected research, examples or behaviour.
4. **Evidence-aware adoption.** Promotion requires attributable evidence,
   independent evaluation, and retention of negative and inconclusive results.
5. **Institutional knowledge compounding.** Validated methodologies can be
   transferred only after review and independent validation.

## Who would actually pay for it?

I would target organisations that develop **proprietary AI capabilities**, rather
than organisations simply consuming AI APIs.

| Customer segment | Problem being solved | Commercial attractiveness [INFERENCE] |
|---|---|---|
| Vertical AI startups | Developing differentiated models with limited engineering budgets | Very high |
| Enterprise AI research teams | Duplicated research and fragmented experimentation | Very high |
| AI consultancies | Managing multiple clients without knowledge leakage | Very high |
| Healthcare and pharmaceutical AI | Research traceability, validation and evidence governance | High |
| Financial services AI | Model risk, reproducibility and controlled adoption | High |
| Industrial and manufacturing AI | Specialised datasets and continuous model improvement | High |
| Universities and research laboratories | Reproducibility and institutional knowledge retention | Medium |
| Independent AI developers | Affordable, structured model development | Medium |
| Generic AI application developers | Basic prompt and API integration | Low |

**Initial target:** AI consultancies and small-to-medium vertical AI companies.

They have a particularly good alignment with the principal-independent
architecture. A consultancy may develop models for several unrelated clients, each
with different datasets, intellectual property, evaluation criteria and
deployment requirements.

They need to reuse engineering knowledge without sharing client knowledge. The
ability to improve their underlying research and development methodology across
engagements, while keeping client data, model behaviour, findings and intellectual
property isolated, could become a compelling commercial differentiator.

## Business model

**Open-source core with a commercial hosted control plane and enterprise
distribution.**

Similar in business structure to GitLab, Langfuse and other open-core
infrastructure companies.

| Offering | Proposed pricing [INFERENCE] | Includes |
|---|---:|---|
| Community | Free | Local harness, CLI, research records, experimentation, portable storage |
| Professional | $49–99/month | Hosted workspace, visualisation, managed integrations |
| Team | $299–799/month | Collaborative research, multiple principals, shared compute management |
| Business | $1,500–5,000/month | Advanced isolation, governance, automation, institutional knowledge |
| Enterprise | $50,000–250,000/year | Private deployment, SSO, compliance controls, support and custom integrations |

These are **pricing hypotheses**, not validated willingness-to-pay figures.

I would also support:

- Bring-your-own inference providers.
- Bring-your-own GPU infrastructure.
- Bring-your-own storage.
- Optional managed compute.
- Fully private and air-gapped deployments.

I would avoid making compute resale the primary business model. That puts the
product into direct competition with infrastructure providers and introduces
unnecessary capital requirements.

## Revenue scenario

A bottom-up scenario is more useful here than quoting a broad AI market-size
report.

| Customer type | Customers | Average monthly revenue | Annual recurring revenue |
|---|---:|---:|---:|
| Professional | 1,000 | $79 | $948,000 |
| Team | 250 | $499 | $1,497,000 |
| Business | 75 | $2,500 | $2,250,000 |
| Enterprise | 20 | $8,000 | $1,920,000 |
| **Total** | **1,345** | — | **$6,615,000** |

This is an illustrative scenario, not a forecast. It excludes compute revenue,
implementation services, churn, infrastructure costs and customer acquisition
costs.

The important observation is that this does not need to become a mass-market
product to support a substantial software business.

## Where the defensibility comes from

The code itself won't be the moat. An increasingly capable coding agent could
reproduce substantial portions of conventional MLOps infrastructure.

The defensibility needs to come from elsewhere.

| Potential moat | Strength [INFERENCE] |
|---|---|
| Experiment tracking | Weak |
| Training orchestration | Weak |
| Dashboards and reporting | Weak |
| Provider integrations | Moderate |
| Research methodology and validated protocols | Strong |
| Accumulated organisational research history | Strong |
| Capability-level evaluation methodology | Strong |
| Evidence-based intervention selection | Strong |
| Validated cross-domain improvement mechanisms | Potentially very strong |
| Ecosystem of domain-specific research programmes | Potentially very strong |

The most interesting long-term opportunity is a **compounding improvement
mechanism**.

For example:

- Il Divino discovers a more effective way to construct contrastive training
  examples.
- A separate principal independently validates the methodology for its own
  domain.
- The harness records the conditions under which the approach succeeds or fails.
- Future principals receive an evidence-backed methodological recommendation
  without receiving either principal's protected material.

The platform becomes more useful as its validated methodologies accumulate. This
creates the possibility of a network effect around transferable research methods
rather than customer data. It would require explicit publication permissions,
independent replication and strict controls against confidential information
leakage. It should not be assumed to exist until demonstrated empirically.

## Biggest commercial risks

### Building too much infrastructure

The current master implementation plan, #109
has 44 work packages. That's a substantial platform.

There is a real risk of spending considerable engineering effort reproducing
functionality that customers already obtain elsewhere.

I would divide the architecture into three categories:

| Build | Integrate | Avoid rebuilding |
|---|---|---|
| Research intelligence | MLflow | GPU infrastructure |
| Capability graphs | Hugging Face | Foundation models |
| Evidence and decisions | Inspect AI | Generic object storage |
| Intervention selection | Langfuse | Training frameworks |
| Controlled knowledge transfer | OpenLineage | Generic annotation editors |
| Improvement attribution | Existing GPU providers | General-purpose BI |

### Foundation models becoming sufficiently capable

If foundation models continue improving rapidly, many customers may stop
fine-tuning altogether.

That's why the harness must remain **intervention-independent**, not merely
model-independent.

A system that can determine when *not* to train a model remains valuable even if
fine-tuning becomes less common.

### Incumbents expanding into the same territory

Weights & Biases, Databricks, Hugging Face and other established vendors have
existing customers, distribution and significant engineering resources.

The product needs a differentiated workflow that customers cannot easily
reproduce by adding another feature to their existing stack.

### Unproven willingness to pay

The absence of an obvious direct competitor is not necessarily evidence of an
underserved market. It can also mean customers do not perceive the combined
problem as sufficiently valuable to purchase a dedicated solution.

That is the most important commercial assumption to validate.

## How I would validate the market

I would use Il Divino itself as the first commercial proof point.

| Phase | Objective | Success criterion |
|---|---|---|
| 1. Internal validation | Operate Il Divino through the harness | Reconstructable, repeatable research and development |
| 2. Generalisation | Onboard a materially different principal | No principal-specific shared-core changes |
| 3. Economic validation | Compare against the existing development workflow | Measurable reduction in cost or engineering effort |
| 4. External discovery | Interview 15–20 qualified AI development teams | Recurring, independently reported pain points |
| 5. Design partnerships | Onboard three external organisations | Sustained use on real development programmes |
| 6. Commercial validation | Convert design partners | At least two paying customers |
| 7. Product expansion | Develop hosted and enterprise capabilities | Repeatable onboarding and retention |

Proposed economic validation targets:

- **30% reduction** in time from research question to evaluated intervention.
- **25% reduction** in unnecessary experimentation expenditure.
- **50% reduction** in onboarding effort for subsequent research domains.
- **100% traceability** for model promotion decisions.
- **Zero unauthorised cross-principal disclosures** in the defined security tests.

These are proposed investment gates, not existing results.

## Overall assessment

| Dimension | Assessment [INFERENCE] |
|---|---:|
| Market need | 8/10 |
| Technical differentiation potential | 9/10 |
| Commercial differentiation today | 5/10 |
| Recurring revenue potential | 8/10 |
| Long-term defensibility potential | 8/10 |
| Open-source adoption potential | 8/10 |
| Ease of commercialisation | 4/10 |
| Technical execution difficulty | 9/10 |
| Strategic value to Il Divino | 10/10 |

## What I would do

I would **continue building the harness, but establish it as a separate product
from Il Divino**, with Il Divino becoming its first reference implementation and
customer.

```mermaid
flowchart TD
    A[Independent AI Research Platform]

    A --> B[Open-source harness]
    A --> C[Commercial control plane]
    A --> D[Integration ecosystem]

    B --> E[Research intelligence]
    B --> F[Experimentation and evaluation]
    B --> G[Continuous improvement]

    C --> H[Hosted collaboration]
    C --> I[Enterprise governance]
    C --> J[Managed execution]

    D --> K[Model providers]
    D --> L[Compute providers]
    D --> M[Existing MLOps tools]

    E & F & G --> N[Principal ecosystem]

    N --> O[Il Divino]
    N --> P[Independent second domain]
    N --> Q[External customers]
```

The commercial positioning I would test is:

> **A continuous research and development platform for specialised artificial
> intelligence. Discover what your models need, determine how to improve them,
> prove that the improvements work, and retain everything your organisation
> learns.**

Not another training platform. Not another experiment tracker. Not another
autonomous research agent.

**An operating system for developing and continuously improving specialised AI
capabilities.**

## Verdict

Proceed, with commercial validation running alongside engineering. The investment
is already strategically justified by Il Divino's own development requirements,
provided the harness demonstrably improves that workflow. The external commercial
opportunity is sufficiently interesting to pursue in parallel, but I would not fund
a large standalone SaaS build until independent customers validate the
differentiation and willingness to pay.
