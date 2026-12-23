# GridSense verification

## Files and coverage

Created app.py, templates/index.html, static/css/style.css, static/js/charts.js, static/js/script.js, requirements.txt, tests/test_project.py, tests/ui.js, documentation/build.py, README.md, this record, output/metrics.json and output/test_day_predictions.csv. Preserved the original script and four outputs under backup before editing. Updated ml_model.py, the forecast CSV, historical PNG, Solution Report PDF and Presentation PPTX in their original locations.

Case Study 04 covers 24 hourly regression estimates for one synthetic city zone, calendar and forecast weather features, historical demand, a chronological baseline and comparison, peak risk, purchase quantities and fallback decisions. The 10-page report and 11-slide presentation are independent of the optional website.

The pipeline uses split-specific scaling, a separate shuffled estimator, fixed calendar indicators, cutoff-aware rolling windows and recent demand, and a six-hour training gap. Measured future humidity and rain are excluded. The final forecast is 31 May 2025. Peak demand is 725.1 MW at 20:00 with 775.857 MW recommended.

| Evaluation | MAE MW | RMSE MW | MAPE % | Peak MAE MW | Peak bias MW |
|---|---:|---:|---:|---:|---:|
| Ridge chronological |20.38|25.95|4.42|25.22|−17.25|
| Random Forest chronological |17.93|23.19|3.98|21.70|−9.77|
| Ridge shuffled |14.99|19.08|4.82|15.77|1.33|

Random Forest performed better on this holdout. Ridge remains the interpretable primary model. The shuffled test samples different hours and allows later training examples. Its lower MAE and higher percentage error do not estimate prospective performance.

## Executed checks

| Check | Status | Evidence or boundary |
|---|---|---|
| Standalone model | PASS | Generated all four research outputs |
| Flask startup | FAIL | Flask missing. Package download failed at DNS resolution. A separate local socket bind returned permission denied |
| API endpoints and CSV transfer | NOT TESTED | Flask client test skipped. app.py compiled |
| Five routes and navigation rendering | PASS | Node component test with minimal DOM and generated payload |
| Browser navigation, chart appearance, mobile layout and download | NOT TESTED | Headless Chrome aborted at startup |
| Generate button request, duplicate prevention and error recovery | PASS | Simulated POST failure and loading state in Node |
| Successful browser-triggered regeneration | NOT TESTED | No running server |
| 24 unique hours, finite nonnegative values, all purchases | PASS | Validated model outputs and independently checked 24 multipliers |
| Both chart datasets and peak bands | PASS | SVG markup checked for 48 targets, four regions and CSV values. Historical PNG visually inspected |
| Metrics | PASS | Computed all three sets. Independently recomputed chronological Ridge metrics and checked a second solver. Forest and shuffled results were not independently replicated |
| Calculator and invalid values | PASS | Both percentages, negative, empty and nonfinite inputs tested in JS |
| Missing files, sensor gap, absent weather and prediction failure | PASS | Python functions tested directly |
| Cutoff and concurrency | PASS | Altered 30 unavailable demand values, compared features, checked lag boundary and lock contention |
| Academic files | PASS | PDF page count, ZIP integrity, slide count and XML parsing. Sampled slide images. Figures and tables generated from outputs |
| PowerPoint playback and full visual review | NOT TESTED | Slides are image-based. No application screenshots included |

Five Python tests passed and one was skipped. Node component tests passed. Local NumPy emitted matrix arithmetic warnings. The validated outputs are finite and Ridge SVD reproduced all chronological metrics within 0.000001. Fixed synthetic data, assumed forecast availability, one test month and illustrative costs limit generalization. Festival and extreme heat escalation require operator judgment.

## Reproduce

```sh
cd /Users/jiyajana/Downloads/jiya
source .venv/bin/activate
python -m pip install -r requirements.txt
python ml_model.py
python documentation/build.py
python -m unittest discover -s tests -v
node tests/ui.js
python app.py
```

For manual acceptance open http://127.0.0.1:5000 and capture Overview after generation, Demand Forecast with both curves and hourly table, Model Evaluation, Risk & Decision Plan with a calculator result, and About Project. Check narrow-screen scrolling and hover values. Download the CSV and compare it with output/forecast_tomorrow.csv.
