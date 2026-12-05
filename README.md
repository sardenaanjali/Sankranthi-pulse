# Sankranthi-pulse
Multi-state South India market, agricultural, and sentiment intelligence analyzer for Sankranthi &amp; Pongal 2027, built with LangChain, Pydantic, and Gemini Google Search grounding.
# Sankranthi Pulse

## Project Overview
This project provides an evidence-first planning intelligence system for the Sankranthi and Pongal 2027 season across five South Indian states[cite: 6, 7]. It separates ground observations, analytical interpretations, and operational preparation decisions across cultural, business, and harvesting perspectives. Using a curated evidence registry alongside Google Gemini and LangChain, the system generates structured assessments and presents them through both a CLI tool and an interactive Streamlit dashboard[cite: 4, 5, 7].

## States Covered
- Andhra Pradesh
- Telangana
- Tamil Nadu
- Kerala
- Karnataka

## Project Objectives
- Evaluate cultural, business, and harvesting/agricultural trends across five South Indian states without forced rankings.
- Decouple dated ground evidence from conditional planning outlooks.
- Maintain strict source verification using a curated snapshot registry and Google Search grounding metadata.
- Deliver 15 distinct state-perspective assessments alongside a unified South India consolidation.
- Provide an interactive dashboard for exploring regional data, filtering evidence, and adjusting readiness checklists[cite: 4, 7].

## Technologies Used
- Python (3.10+)[cite: 6]
- Google Gemini AI (`gemini-3.6-flash`)[cite: 1, 7]
- LangChain (`langchain-core`, `langchain-google-genai`)[cite: 8]
- Pydantic (Structured schema validation)[cite: 8]
- Streamlit[cite: 4, 8]
- Pandas[cite: 4, 8]
- JSON / CSV
- Pytest, Ruff, MyPy, Bandit (Testing, linting, type checking, and security scanning)[cite: 6, 9]

## Project Workflow
1. Load curated, dated evidence records, regional business hubs, and reference websites from the local registry (`data/`).
2. Execute state-level analysis across cultural, business, and harvesting perspectives either offline or via live Gemini + LangChain structured-output chains.
3. Optionally discover candidate evidence using Gemini + Google Search grounding, saving verified metadata URLs separately for manual review.
4. Validate all 15 state-perspective assessments and generate a South India consolidation report.
5. Export structured JSON reports and tabular CSV summaries.
6. Visualize matrices, filterable evidence logs, and assumption-driven readiness checklists in the Streamlit dashboard[cite: 4, 7].

## Key Features
- **Five-State Comparative Matrix:** Compares Andhra Pradesh, Telangana, Tamil Nadu, Kerala, and Karnataka across cultural, business, and harvesting perspectives.
- **Offline & Live Execution Modes:** Run completely offline against the packaged snapshot or generate fresh live assessments with checkpoint resume support (`--resume`).
- **Evidence Explorer:** Filter records by state, perspective, topic, publisher, publication date interval, and time period.
- **Readiness Planner:** Dynamically updates operational preparation checklists based on hypothetical assumptions without inventing demand or revenue figures.
- **Grounded Candidate Research:** Restricts candidate evidence URLs strictly to Google Search metadata rather than model-generated text.
- **Automated Verification & Quality Assurance:** Includes manifest verification (`--verify`), unit tests, type checking, and security linting[cite: 4, 6, 7, 9].

## Project Outputs
The project generates:
- Structured JSON season reports (`report.json`) containing dated evidence and assessments.
- Tabular CSV exports for spreadsheet analysis.
- 15 validated state-perspective assessments (covering rationale, conditional outlook, limitations, opportunities, risks, and preparation).
- A South India regional consolidation summarizing common business trends, regional differences, opportunities, agricultural trends, and overall sentiment.
- An interactive multi-tab Streamlit dashboard (`dashboard.py`)[cite: 4, 7].

## How to Run the Project
1. **Clone the repository**
   ```bash
   git clone [https://github.com/sardenaanjali/Sankranthi-pulse.git](https://github.com/sardenaanjali/Sankranthi-pulse.git)

1. **Open the project folder**
   ```bash
   cd Sankranthi-Pongal-Sentiment-Analysis
Install dependencies

Bash
pip install -r requirements.txt
Configure your API key
Copy .env.example to .env in the project folder and add your API key (GOOGLE_API_KEY or GEMINI_API_KEY).

(Note: .env is excluded via .gitignore—never upload your .env file or API key to GitHub.)

Run the CLI analysis (Offline or Live)

Bash
python main.py --all --offline
Run the dashboard

Bash
streamlit run dashboard.py
Important Note
This dataset represents a curated 4 December 2026 pre-festival snapshot rather than a live news feed or a representative survey of public opinion. Cells marked as Insufficient Data indicate a lack of current-season evidence and still provide conditional planning outlooks without claiming actual post-festival outcomes.

Future Enhancements
Expand curated evidence coverage for states and perspectives currently marked as Insufficient Data.

Automate verification workflows for candidate evidence gathered via Google Search grounding.

Integrate regional language news sources across Telugu, Tamil, Kannada, and Malayalam.

Add post-festival outcome tracking to compare January 2027 actuals against pre-season conditional outlooks.

Author
Sardena Anjali
