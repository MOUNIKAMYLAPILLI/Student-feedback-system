🎓 Student Feedback Sentiment Analysis System

📌 Project Overview

The Student Feedback Sentiment Analysis System is a web-based application that collects student feedback and uses Natural Language Processing (NLP) and Machine Learning techniques to analyze students' opinions automatically.

The system classifies feedback into Positive, Negative, and Neutral sentiments and generates visual reports to help faculty understand student satisfaction and improve teaching quality.

✨ Features

- 📝 Student feedback submission.
- 🤖 Automatic sentiment analysis using NLP and Machine Learning.
- ⭐ AI-based feedback rating.
- 🏫 Faculty selection based on departments.
- 📊 Interactive dashboard with sentiment charts.
- 🔄 Real-time feedback updates.
- 💾 Permanent feedback storage using SQLite.
- 📥 Export feedback reports to Excel.
- 📋 View previously submitted feedback.

🛠️ Technologies Used

Technology| Purpose
Python| Backend development
Flask| Web framework
Flask-SocketIO| Real-time updates
NLP & Machine Learning| Sentiment analysis
SQLite| Database management
HTML, CSS, JavaScript| Frontend development
OpenPyXL| Excel report generation

⚙️ How It Works

1. Students select their department and faculty.
2. Students submit their feedback in text format.
3. The NLP model analyzes the feedback.
4. The system predicts the sentiment.
5. AI automatically generates a rating.
6. Feedback results are displayed on the dashboard.
7. Faculty can view reports and export feedback to Excel.

📂 Project Structure

Student-Feedback-System/
│
├── backend/
│   ├── app.py
│   ├── model.pkl
│   └── feedback.db
│
├── frontend/
│   ├── index.html
│   ├── style.css
│   └── script.js
│
├── requirements.txt
└── README.md

Note: Update the folder structure according to your actual project files.

🚀 Installation & Setup

Step 1: Clone the repository

git clone YOUR_GITHUB_REPOSITORY_LINK

Step 2: Navigate to the project folder

cd Student-Feedback-System

Step 3: Install dependencies

pip install -r requirements.txt

Step 4: Run the application

python app.py

Step 5: Open in browser

http://127.0.0.1:5000

🎯 Project Objectives

- Automate student feedback analysis.
- Reduce manual feedback evaluation.
- Identify student satisfaction levels.
- Help faculty improve teaching methods.
- Provide data-driven insights through visualizations.

🔮 Future Enhancements

- Multilingual feedback analysis.
- Advanced Deep Learning models.
- Automated faculty performance reports.
- Improved sentiment prediction accuracy.
- Student feedback analytics with advanced dashboards.

👩‍💻 Developed By

Mylapilli Mounika

B.Tech – Computer Science and Engineering (AI & ML)

📄 License

This project is developed for educational and academic purposes.
