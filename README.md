# Smart Hire AI

Resume search for recruiters. You upload resumes as PDFs, the app turns each one into a structured profile, and then you can search across all of them by typing what you're looking for, for example "React developers with 2+ years of experience".

## How it's put together

There are three parts:

- **`client/`**: React (Vite) front end, using React Query and React Router.
- **`server/`**: Node and Express API with MongoDB (Mongoose), JWT login and bcrypt for passwords.
- **`AIServer/`**: a FastAPI service that does the resume work. For each upload it:
  1. pulls the text out of the PDF with PyMuPDF
  2. asks Gemini to turn it into structured fields (skills, experience, education and so on)
  3. embeds the profile with sentence-transformers and adds it to a FAISS index

  For a search, it works out what the query is asking for, applies any filters, pulls likely matches from FAISS and has the LLM rank them.

  Endpoints: `/upload_resume/`, `/search_resume/` and `/stats`.

## Running it locally

AI service:

~~~bash
cd AIServer
pip install -r requirements.txt
# put GEMINI_API_KEY=your-key in a .env file
uvicorn main:app --reload
~~~

API server (needs a .env with the port, a MongoDB connection string and a JWT secret):

~~~bash
cd server
npm install
npm run dev
~~~

Front end:

~~~bash
cd client
npm install
npm run dev
~~~
