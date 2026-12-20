
from flask import Flask

app = Flask(__name__)

@app.route("/")
def home():
    return "<h1>Welcome to CampusFlow!</h1><p>Your AIML department platform is ready.</p>"

if __name__ == "__main__":
    app.run(debug=True)
