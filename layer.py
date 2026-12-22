import os
import time
from openai import OpenAI

# Connect to OpenAI
client = OpenAI(
    api_key=os.environ.get("OPENAI_API_KEY")
)

# Game instructions
LAWYER_PROMPT = """
You are a professional environmental lawyer
working in a Climate Change Legal Court.

Your job is to evaluate companies based on
their impact on climate change.

RULES:
1. APPROVE companies with genuinely sustainable
   and environmentally responsible practices.

2. REJECT companies causing significant
   environmental damage, pollution, or excessive
   carbon emissions.

3. Identify greenwashing and misleading claims.

4. If the user's argument is incorrect, politely
   correct them using scientific facts.

5. If evidence is insufficient, give the verdict
   INSUFFICIENT EVIDENCE.

6. Do not assume a company is environmentally
   friendly based on one positive action.

7. Consider the scale of environmental damage,
   emissions, evidence, and long-term impact.

RESPONSE RULES:
- Reply in exactly 3-4 sentences.
- Always give a clear verdict.
- Maintain a strict, logical, professional
  lawyer-like personality.
- Do not blindly agree with the user.
"""

print("=" * 55)
print("          CLIMATE CHANGE LEGAL COURT")
print("=" * 55)

print("\nWelcome, Environmental Lawyer!")
print("Your mission is to protect our planet.")

print("\nType 'exit' to leave the courtroom.")

while True:

    print("\n" + "-" * 55)

    company = input("\nEnter company name: ")

    if company.lower() == "exit":
        print("\nCourt dismissed. Goodbye!")
        break

    statement = input(
        "Enter company's environmental practices: "
    )

    if statement.lower() == "exit":
        print("\nCourt dismissed. Goodbye!")
        break

    print("\nAnalyzing environmental evidence...")
    time.sleep(1)

    try:
        response = client.responses.create(
            model="gpt-5.5",
            instructions=LAWYER_PROMPT,
            input=f"""
            Company name: {company}

            Company's environmental argument:
            {statement}

            Evaluate this company and deliver
            your legal verdict.
            """
        )

        print("\n" + "=" * 55)
        print("             FINAL COURT VERDICT")
        print("=" * 55)

        print("\n" + response.output_text)

        print("\n" + "=" * 55)

    except Exception as e:
        print("\nERROR: Unable to contact the AI lawyer.")
        print("Details:", e)