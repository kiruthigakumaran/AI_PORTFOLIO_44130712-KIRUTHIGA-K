import streamlit as st
import pandas as pd
import json
from groq import Groq

# Page configuration
st.set_page_config(
    page_title="Job Posting Skill Extractor",
    page_icon="💼",
    layout="wide"
)

# Application title
st.title("💼 Job Posting Skill Extractor")
st.write("Upload job postings to discover the most in-demand skills.")

# Required CSV columns
required_columns = [
    "job_id",
    "company",
    "role",
    "location",
    "experience",
    "description"
]

# Skill synonyms
synonyms = {
    "javascript": ["js"],
    "machine learning": ["ml"],
    "artificial intelligence": ["ai"],
    "natural language processing": ["nlp"],
    "amazon web services": ["aws"]
}


def normalize_skill(skill):
    skill = skill.strip().lower()

    for main_skill, alternatives in synonyms.items():
        if skill == main_skill or skill in alternatives:
            return main_skill.title()

    return skill.title()


def verify_skill(skill, description):
    description = description.lower()
    skill = skill.strip().lower()

    for main_skill, alternatives in synonyms.items():
        if skill == main_skill or skill in alternatives:
            return (
                main_skill in description
                or any(word in description for word in alternatives)
            )

    return skill in description


# CSV upload
st.header("1. Upload Job Postings")

uploaded_file = st.file_uploader(
    "Choose your job postings CSV file",
    type=["csv"]
)

if uploaded_file is not None:

    try:
        df = pd.read_csv(uploaded_file)

        st.success("CSV file uploaded successfully!")

        # Validate columns
        if not all(column in df.columns for column in required_columns):
            st.error("Your CSV file is missing some required columns.")

        else:
            st.success("All required columns are present!")

            st.subheader("Uploaded Job Postings")
            st.dataframe(df)

            # Select role
            st.header("2. Select Job Role")

            roles = sorted(df["role"].dropna().unique())

            if len(roles) == 0:
                st.warning("No job roles were found in the CSV file.")

            else:
                selected_role = st.selectbox(
                    "Choose the job role you are interested in:",
                    roles
                )

                filtered_df = df[df["role"] == selected_role]

                st.subheader("Job Postings for Selected Role")
                st.dataframe(filtered_df)

                # Analyze button
                if st.button("Analyze Job Descriptions"):

                    api_key = st.secrets.get("GROQ_API_KEY", "")

                    if not api_key:
                        st.error(
                            "Groq API key not found. "
                            "Please configure it in .streamlit/secrets.toml."
                        )

                    else:
                        client = Groq(api_key=api_key)

                        # Read prompt
                        try:
                            with open("prompts/prompts.md", "r", encoding="utf-8") as file:
                                prompt_template = file.read()

                        except FileNotFoundError:
                            st.error("prompts/prompts.md file was not found.")
                            st.stop()

                        results = []
                        dropped_skills = 0

                        with st.spinner("Groq AI is extracting skills..."):

                            try:
                                for _, row in filtered_df.iterrows():

                                    response = client.chat.completions.create(
                                        model="openai/gpt-oss-20b",
                                        messages=[
                                            {
                                                "role": "system",
                                                "content": prompt_template
                                            },
                                            {
                                                "role": "user",
                                                "content": row["description"]
                                            }
                                        ],
                                        response_format={"type": "json_object"}
                                    )

                                    skills = json.loads(
                                        response.choices[0].message.content
                                    )

                                    verified_technical = []
                                    verified_soft = []

                                    for skill in skills.get("technical_skills", []):
                                        if verify_skill(skill, row["description"]):
                                            verified_technical.append(
                                                normalize_skill(skill)
                                            )
                                        else:
                                            dropped_skills += 1

                                    for skill in skills.get("soft_skills", []):
                                        if verify_skill(skill, row["description"]):
                                            verified_soft.append(
                                                normalize_skill(skill)
                                            )
                                        else:
                                            dropped_skills += 1

                                    results.append({
                                        "job_id": row["job_id"],
                                        "role": row["role"],
                                        "technical_skills": ", ".join(
                                            verified_technical
                                        ),
                                        "soft_skills": ", ".join(
                                            verified_soft
                                        )
                                    })

                            except Exception as e:
                                st.error(f"An error occurred during analysis: {e}")
                                st.stop()

                        # Display results
                        results_df = pd.DataFrame(results)

                        st.success("Skill extraction completed!")

                        st.write("Unsupported skills removed:", dropped_skills)

                        st.subheader("3. Extracted Skills")
                        st.dataframe(results_df)

                        # Count technical skills
                        all_technical_skills = []

                        for skills in results_df["technical_skills"]:
                            all_technical_skills.extend(
                                [
                                    skill.strip()
                                    for skill in skills.split(",")
                                    if skill.strip()
                                ]
                            )

                        technical_counts = pd.Series(
                            all_technical_skills
                        ).value_counts()

                        st.subheader("4. Top Technical Skills")

                        if not technical_counts.empty:
                            st.dataframe(
                                technical_counts.head(10).rename_axis(
                                    "Skill"
                                ).reset_index(name="Count")
                            )

                            st.bar_chart(technical_counts.head(10))
                        else:
                            st.info("No verified technical skills were found.")

                        # Count soft skills
                        all_soft_skills = []

                        for skills in results_df["soft_skills"]:
                            all_soft_skills.extend(
                                [
                                    skill.strip()
                                    for skill in skills.split(",")
                                    if skill.strip()
                                ]
                            )

                        soft_counts = pd.Series(
                            all_soft_skills
                        ).value_counts()

                        st.subheader("5. Top Soft Skills")

                        if not soft_counts.empty:
                            st.dataframe(
                                soft_counts.head(10).rename_axis(
                                    "Skill"
                                ).reset_index(name="Count")
                            )

                            st.bar_chart(soft_counts.head(10))
                        else:
                            st.info("No verified soft skills were found.")

                        # AI summary
                        st.subheader("6. AI Skill Demand Summary")

                        try:
                            summary_response = client.chat.completions.create(
                                model="openai/gpt-oss-20b",
                                messages=[
                                    {
                                        "role": "user",
                                        "content": f"""
                                        Analyze these skill counts for the
                                        job role {selected_role}.

                                        Technical skills:
                                        {technical_counts.head(10).to_dict()}

                                        Soft skills:
                                        {soft_counts.head(10).to_dict()}

                                        Explain which skills are most demanded
                                        and which skills candidates should
                                        prioritize learning.
                                        Use simple English.
                                        """
                                    }
                                ]
                            )

                            st.write(
                                summary_response.choices[0].message.content
                            )

                        except Exception as e:
                            st.warning(f"AI summary could not be generated: {e}")

                        # Download results
                        st.subheader("7. Download Results")

                        csv_data = results_df.to_csv(
                            index=False
                        ).encode("utf-8")

                        st.download_button(
                            label="Download Extracted Skills as CSV",
                            data=csv_data,
                            file_name="extracted_skills.csv",
                            mime="text/csv"
                        )

    except Exception as e:
        st.error(f"Could not read the CSV file: {e}")