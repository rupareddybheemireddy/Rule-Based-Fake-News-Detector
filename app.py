import sqlite3
from flask import Flask, render_template, request, redirect, url_for
from datetime import datetime
from textblob import TextBlob

app = Flask(__name__)

# --- 1. DATABASE SETUP ---
def init_db():
    conn = sqlite3.connect('news.db')
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS reports (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT,
            source TEXT,
            content TEXT,
            score INTEGER,
            label TEXT,
            date TEXT
        )
    ''')
    conn.commit()
    conn.close()

# Initialize the DB on startup
init_db()

# --- 2. MAIN ANALYSIS ROUTE ---
@app.route('/', methods=['GET', 'POST'])
def index():
    if request.method == 'POST':
        title = request.form.get('title', 'Untitled')
        source = request.form.get('source', '').strip().lower()
        content = request.form.get('content', '').lower()

        # STEP A: BASE RISK (0-Start Differential Logic)
        score = 0
        reasons = []

        # STEP B: AUTHORITY VALIDATION (Whitelist)
        trusted_sources = ['bbc', 'reuters', 'the hindu', 'ndtv', 'pib', 'times of india', 'ap news']
        if any(ts in source for ts in trusted_sources):
            score += 0 
            reasons.append(f"✅ Source '{source}' verified via Official Whitelist.")
        else:
            score += 30 
            reasons.append(f"❌ WARNING: '{source}' failed Authority Validation (Unrecognized Source).")

        # STEP C: STYLOMETRIC ANALYSIS (Punctuation & Case)
        if "!" in title:
            score += 10
            reasons.append("🚩 Sensationalist punctuation (!) detected in headline.")
        if title.isupper() and len(title) > 10:
            score += 15
            reasons.append("🚩 Formatting Alert: Excessive capitalization used.")

        # STEP D: SEMANTIC ANALYSIS (Keyword Heuristics)
        fake_keywords = ['shocking', 'conspiracy', 'miracle', 'secret', 'alert', 'breaking', 'exposed']
        found = [w for w in fake_keywords if w in content or w in title.lower()]
        if found:
            score += 20
            reasons.append(f"🚩 Linguistic Red Flags: {', '.join(found)} detected.")

        # STEP E: NLP PROCESSING (Sentiment & Subjectivity)
        analysis = TextBlob(content)
        
        # Penalty for high opinion/subjectivity
        if analysis.sentiment.subjectivity > 0.6:
            score += 15
            reasons.append("🚩 NLP Analysis: Text detected as highly Subjective/Opinionated.")
        
        # Penalty for extreme emotional polarity
        if abs(analysis.sentiment.polarity) > 0.5:
            score += 10
            reasons.append("🚩 NLP Analysis: Emotional/Extreme language detected.")

        # Final Score Cap
        score = max(0, min(100, score))

        # STEP F: CLASSIFICATION (Updated to Threshold 50)
        if score >= 50:
            label, color = "Likely Fake / High Risk", "#dc3545"
        elif score >= 35:
            label, color = "Suspicious / Unverified", "#ffc107"
        else:
            label, color = "Likely Real / Trusted", "#28a745"

        explanation_text = " ".join(reasons)
        date_now = datetime.now().strftime("%Y-%m-%d %H:%M")

        # Save Result to SQLite
        conn = sqlite3.connect('news.db')
        cursor = conn.cursor()
        cursor.execute("INSERT INTO reports (title, source, content, score, label, date) VALUES (?, ?, ?, ?, ?, ?)",
                       (title, source, content, score, label, date_now))
        conn.commit()
        conn.close()

        return render_template('report.html', score=score, label=label, headline=title, 
                               source=source, explanation=explanation_text, color=color)

    return render_template('index.html')

# --- 3. DATA PERSISTENCE & ANALYTICS ---
@app.route('/history')
def history():
    conn = sqlite3.connect('news.db')
    cursor = conn.cursor()
    # Fetching ID, Title, Score, Label, and Date for the History Table
    cursor.execute("SELECT id, title, score, label, date FROM reports ORDER BY id DESC")
    data = cursor.fetchall()
    conn.close()
    return render_template('history.html', reports=data)

@app.route('/delete/<int:id>')
def delete_report(id):
    conn = sqlite3.connect('news.db')
    cursor = conn.cursor()
    cursor.execute("DELETE FROM reports WHERE id = ?", (id,))
    conn.commit()
    conn.close()
    return redirect(url_for('history'))

@app.route('/dashboard')
def dashboard():
    conn = sqlite3.connect('news.db')
    cursor = conn.cursor()
    
    # 1. Total Scans
    cursor.execute("SELECT COUNT(*) FROM reports")
    total = cursor.fetchone()[0]
    
    # 2. High Risk Count (Updated to Threshold 50)
    cursor.execute("SELECT COUNT(*) FROM reports WHERE score >= 50")
    fake = cursor.fetchone()[0]
    
    # 3. Trusted Count (Below 35)
    cursor.execute("SELECT COUNT(*) FROM reports WHERE score < 35")
    real = cursor.fetchone()[0]
    
    # 4. Suspicious Count (Between 35 and 49)
    suspicious = total - (fake + real)
    conn.close()
    
    # Calculate Percentages for the UI
    f_per = (fake/total*100) if total > 0 else 0
    r_per = (real/total*100) if total > 0 else 0
    s_per = (suspicious/total*100) if total > 0 else 0
    
    return render_template('dashboard.html', total=total, fake=fake, real=real, 
                           suspicious=suspicious, f_per=f_per, r_per=r_per, s_per=s_per)

if __name__ == '__main__':
    app.run(debug=True)