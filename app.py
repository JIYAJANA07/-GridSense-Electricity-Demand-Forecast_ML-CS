"""Local GridSense dashboard."""
from io import BytesIO
from flask import Flask, jsonify, render_template, send_file
import ml_model as ml

app = Flask(__name__)
app.json.sort_keys = False


@app.get("/")
def index():
    return render_template("index.html")


@app.get("/api/forecast")
@app.get("/api/metrics", defaults={"part":"metrics"})
@app.get("/api/test-day", defaults={"part":"test"})
@app.get("/api/download", defaults={"part":"download"})
def outputs(part=None):
    with ml.locked():
        data = ml.read_outputs(ml.OUT)
        if part=="download":
            name = "forecast_tomorrow.csv"
            return send_file(BytesIO((ml.OUT/name).read_bytes()),mimetype="text/csv",
                             as_attachment=True,download_name=name)
        return jsonify(data[part] if part else data)


@app.post("/api/generate")
def generate():
    return jsonify(ml.generate())


@app.errorhandler(BlockingIOError)
def busy(error):
    return jsonify(error="Generation in progress. Try again shortly."),409


@app.errorhandler(FileNotFoundError)
def missing(error):
    return jsonify(error="Outputs missing. Generate a forecast to begin."),404


@app.errorhandler(Exception)
def failed(error):
    from werkzeug.exceptions import HTTPException
    if isinstance(error,HTTPException):
        return jsonify(error=error.name),error.code
    app.logger.exception("Forecast operation failed")
    return jsonify(error="Unable to generate or validate results. Check the terminal and retry."),500


if __name__=="__main__":
    app.run(host="127.0.0.1",port=5000,debug=False)
