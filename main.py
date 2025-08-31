import uvicorn
from fastapi import FastAPI, UploadFile, File, Form
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
import tempfile, os
from typing import List

from api import main as run_pipeline
from db import save_result, get_all_results, db
from email_utils import send_email

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],  # adjust for your frontend
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.post("/run-pipeline")
async def trigger_pipeline_from_uploads(
    name: str = Form(...),
    email: str = Form(...),
    jd: UploadFile = File(...),
    resumes: List[UploadFile] = File(...),
):
    try:
        temp_dir = tempfile.mkdtemp()
        resume_folder = os.path.join(temp_dir, "resumes")
        jd_folder = os.path.join(temp_dir, "jd")

        os.makedirs(resume_folder, exist_ok=True)
        os.makedirs(jd_folder, exist_ok=True)

        # Save JD
        jd_path = os.path.join(jd_folder, str(jd.filename))
        with open(jd_path, "wb") as f:
            f.write(await jd.read())

        # Save resumes
        resume_paths = []
        for resume in resumes:
            resume_path = os.path.join(resume_folder, str(resume.filename))
            with open(resume_path, "wb") as f:
                f.write(await resume.read())
            resume_paths.append(resume_path)

        # Run pipeline
        results = run_pipeline(resume_folder, jd_folder)

        # Loop through each resume result
        for r in results:
            # Get the inner dict (resume_vs_jd comparison)
            inner_key = next((k for k in r.keys() if k != "shortlisted"), None)
            if inner_key and isinstance(r[inner_key], dict):
                overall_score = r[inner_key].get("OverallMatchPercentage", 0)
                r["shortlisted"] = "yes" if overall_score > 60 else "no"
            else:
                r["shortlisted"] = "no"

        # Save in MongoDB
        record = {
            "jd": jd.filename,
            "resumes": [r.filename for r in resumes],
            "results": results,
        }
        record_id = save_result(record)
        print("Data saved into db")

        # Send email summary (shortlisted info included)
        email_body = f"Hello {name},\n\nHere are your results:\n"
        for r in results:
            email_body += f"- {r.get('filename', 'Unknown')}: Overall {r.get('overall', 0)}% → Shortlisted: {r['shortlisted']}\n"

        send_email(
            to_email=email,
            subject="Resume Shortlisting Results",
            body=email_body
        )

        return JSONResponse(
            content={
                "status": "success",
                "message": "Processed successfully",
                "record_id": record_id,
                "results": results,
            },
            status_code=200,
        )

    except Exception as e:
        print("[ERROR] Pipeline failed:", e)
        return JSONResponse(content={"status": "error", "message": str(e)}, status_code=500)

@app.get("/history")
async def get_history():
    try:
        results = get_all_results()
        return {"status": "success", "history": results}
    except Exception as e:
        return {"status": "error", "message": str(e)}

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run("main:app", host="0.0.0.0", port=port, reload=False)