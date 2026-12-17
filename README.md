# RecallOps
On-call engineers lose time rediscovering fixes. RecallOps remembers past incidents, including which fixes failed.

## Run
    pip install -r requirements.txt
    cp .env.example .env      # add your Hindsight Cloud and Groq keys
    streamlit run app.py

## How Hindsight is used
- **retain**: stores post-mortems, and the outcome of each new incident.
- **recall**: finds incidents relevant to the current alert and passes them to the LLM.
- The UI shows answers with and without memory side by side.

Sample incidents are synthetic.

## Demo script (about 2 minutes)
1. Use a new HINDSIGHT_BANK name so memory starts empty. Diagnose the default alert: both answers are generic.
2. Click "Load sample incidents" and diagnose again. The memory answer should point to PgBouncer and warn against restarts.
3. Diagnose: "notification-service emails delayed, queue depth rising". Save a root cause and fix under "Close the loop".
4. Diagnose it again: the agent should now use what you just taught it.
