import os
import random
from google import genai

# GEMINI API CONNECTION
client = genai.Client(
    api_key=os.environ["GEMINI_API_KEY"]
)

MODEL = "gemini-3.8-flash"

companies = [
    {
        "name": "CoalPower Industries",
        "industry": "Coal electricity",
        "impact": "Very high carbon emissions",
        "defence": "Affordable electricity and employment",
        "lawyer": "Aggressive Corporate Lawyer"
    },
    {
        "name": "GreenMotion EV",
        "industry": "Electric vehicles",
        "impact": "Battery production and electricity emissions",
        "defence": "Reduces dependence on petrol and diesel",
        "lawyer": "Confident Environmental Lawyer"
    },
    {
        "name": "FastFashion Global",
        "industry": "Fast fashion",
        "impact": "Textile waste, water consumption and emissions",
        "defence": "Affordable clothing and employment",
        "lawyer": "Clever and Manipulative Lawyer"
    },
    {
        "name": "ForestFirst Industries",
        "industry": "Sustainable forestry",
        "impact": "Depends on forest management",
        "defence": "Reforestation and responsible harvesting",
        "lawyer": "Honest Evidence-Based Lawyer"
    },
    {
        "name": "PetroMax Energy",
        "industry": "Oil and gas",
        "impact": "Significant greenhouse gas emissions",
        "defence": "Energy security and economic development",
        "lawyer": "Defensive Experienced Lawyer"
    },
    {
        "name": "SolarFuture Energy",
        "industry": "Solar energy",
        "impact": "Manufacturing and disposal impacts",
        "defence": "Renewable electricity",
        "lawyer": "Passionate Green Lawyer"
    },
    {
        "name": "MegaPlastic Corporation",
        "industry": "Plastic manufacturing",
        "impact": "Fossil fuel consumption and plastic pollution",
        "defence": "Affordable packaging and useful materials",
        "lawyer": "Aggressive Argumentative Lawyer"
    },
    {
        "name": "AgroGreen Farming",
        "industry": "Agriculture",
        "impact": "Fertilizer emissions and livestock methane",
        "defence": "Food security and sustainable farming",
        "lawyer": "Friendly Scientific Lawyer"
    }
]

SYSTEM_PROMPT = """
You are a professional environmental defence lawyer.

The human player is the JUDGE.

YOUR ROLE:
- Defend your assigned company.
- Be persuasive and intelligent.
- Follow your assigned lawyer personality.
- Highlight economic benefits and positive contributions.
- Acknowledge environmental problems honestly.
- Never invent facts or statistics.
- Never give the final verdict.

OPENING ARGUMENT:
- Introduce the company.
- Defend its right to operate.
- Use only 3-4 sentences.

AFTER THE JUDGE'S VERDICT:
- Reveal important environmental facts.
- Evaluate whether the judge made a justified decision.
- Explain mistakes politely.
- Consider whether conditional approval could be appropriate.
- Keep the evaluation within 3-4 sentences.

The judge always has the final authority.
"""

def generate_ai(prompt):

    response = client.models.generate_content(
        model=MODEL,
        contents=prompt,
        config={
            "system_instruction": SYSTEM_PROMPT,
            "temperature": 0.7
        }
    )

    return response.text


def opening_argument(company):

    prompt = f"""
    Represent this company in court:

    Company: {company['name']}
    Industry: {company['industry']}
    Climate impact: {company['impact']}
    Defence: {company['defence']}

    Your lawyer personality: {company['lawyer']}

    Introduce yourself and defend the company.
    Give exactly 3-4 sentences.
    """

    return generate_ai(prompt)


def evaluate_judge(company, verdict):

    prompt = f"""
    The company is: {company['name']}
    Industry: {company['industry']}
    Environmental impact: {company['impact']}
    Defence: {company['defence']}

    The human judge decided: {verdict}

    Evaluate the judge's decision using environmental
    science and logical reasoning.

    Explain:
    1. Whether the verdict is environmentally justified.
    2. Important facts the judge should consider.
    3. Whether conditions could improve the company.

    Give exactly 3-4 sentences.

    The human judge has the final authority.
    Do not change their verdict.

    At the end, write:
    SCORE: +10
    if justified, or SCORE: -5 if unjustified.
    """

    return generate_ai(prompt)


# MAIN GAME

score = 0
rounds = 0

selected_companies = random.sample(companies, len(companies))

print("=" * 55)
print("       CLIMATE COURT: THE ENVIRONMENTAL TRIAL")
print("=" * 55)

print("\nYou are the JUDGE.")
print("Eight companies are waiting for their trial.")

input("\nPress ENTER to start the court...")

for company in selected_companies:

    rounds += 1

    print("\n" + "=" * 55)
    print(f"ROUND {rounds}/8")
    print("=" * 55)

    print("\nCOMPANY:", company["name"])
    print("LAWYER:", company["lawyer"])

    try:

        print("\nThe defence lawyer is speaking...\n")

        argument = opening_argument(company)

        print(argument)

        print("\n" + "-" * 55)
        print("              JUDGE'S DECISION")
        print("-" * 55)

        while True:

            verdict = input(
                "\nAPPROVE or REJECT: "
            ).strip().upper()

            if verdict in ["APPROVE", "REJECT"]:
                break

            print("Please enter APPROVE or REJECT.")

        print("\nExamining environmental evidence...\n")

        evaluation = evaluate_judge(company, verdict)

        print("ENVIRONMENTAL EVALUATION")
        print("-" * 55)
        print(evaluation)

        if "SCORE: +10" in evaluation:
            score += 10
        elif "SCORE: -5" in evaluation:
            score -= 5

        print("\nCURRENT SCORE:", score)

    except Exception as e:
        print("\nGemini API Error:", e)
        break

    input("\nPress ENTER for the next trial...")

print("\n" + "=" * 55)
print("                COURT CLOSED")
print("=" * 55)

print("Companies tried:", rounds)
print("Final awareness score:", score)

if score >= 65:
    print("RANK: CLIMATE CHAMPION")
elif score >= 40:
    print("RANK: ENVIRONMENTAL ADVOCATE")
elif score >= 15:
    print("RANK: DEVELOPING JUDGE")
else:
    print("RANK: CLIMATE COURT TRAINEE")

print("\nThank you for protecting our planet!")