# GridSense — Electricity Demand Forecasting System

Jiya Jana · 150096725167 · Demis Hassabis · Machine Learning Fundamentals · Case Study 04

Estimate the next 24 hourly loads for a city zone at 18:00. The study compares Ridge regression with Random Forest and turns predictions into illustrative purchase quantities.

## Start on macOS or Linux

Open Terminal in the project directory. Use Python 3.9–3.12. If the project already has a working .venv, skip the environment creation command.

```sh
cd /Users/jiyajana/Downloads/jiya
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python ml_model.py
python app.py
```

The install needs access to the Python package index. Open http://127.0.0.1:5000 in a browser and leave Terminal running. Press Control-C to stop. In a new terminal activate the environment again. The two Python entry points run independently. Generate Forecast rebuilds missing outputs and reruns the same seeded simulation. Results should repeat. If Flask is missing, verify that the install completed in the active environment.

## Project map

- ml_model.py generates data with NumPy and pandas, trains scikit-learn regressors and draws the historical Matplotlib chart.
- app.py serves the Flask API and templates/index.html. static/css and static/js contain styles, navigation and a local interactive SVG chart library. Hover, tap or focus an hour. Scroll horizontally on small screens.
- output/forecast_tomorrow.csv contains 24 dated estimates, reserves, purchases and prediction source. output/metrics.json contains all three evaluations. output/test_day_predictions.csv and output/ml_test_day_curve.png describe the last historical day.
- The PDF and PPTX in output are the compulsory submissions. The dashboard is optional. Run python documentation/build.py after a model rerun to refresh the figures. Review the interpretation if assumptions or dates change. The builder uses the original slide package in backup/output. Slides are rendered as full-page images.
- backup preserves the original script and outputs. tests holds Python and JavaScript checks. See FINAL_VERIFICATION.md for coverage.

## How to interpret the results

The synthetic clock ends on 30 May 2025. At the 18:00 issue, the last completed reading is 17:00–18:00. For target hours 00–17 the newest same-hour value is one day old, otherwise two days old. Seven eligible same-hour readings and the previous week's value supplement the model. The historical test simulates successive evenings with a fixed model. A separate shuffled Ridge mixes calendar periods and can train on future observations. Use chronological results for planning.

Historical weather inputs are simulated forecasts. The final day uses the issue day's available mean forecast. No live weather or actual next-day load is retrieved. Heat and holiday flags support manual review of extremes. Sensor gaps use available same-hour history, then older weekly readings. Invalid model predictions use weekly history. Insufficient history stops generation. The fixed generator supplies complete training labels.

The 5:1 shortage-to-surplus cost ratio and 7% peak / 5% off-peak purchase allowances are uncalibrated examples. Peak hours include 07–10 and 18–22. Multiply each published MW estimate by 1.07 or 1.05. The emergency example 640 MW × 1.10 = 704 MW is separate. This simulation cannot establish real purchasing savings.

The file lock uses POSIX fcntl. Use macOS or Linux. Node.js is optional for the JavaScript test only. No database or external chart service is needed.
## Live Demo

GridSense is deployed on Render and can be accessed online.

[Launch GridSense Application](https://gridsense-electricity-demand-forecast-ml.onrender.com)