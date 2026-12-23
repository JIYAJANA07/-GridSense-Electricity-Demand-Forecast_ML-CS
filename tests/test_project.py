import unittest, tempfile, json, zipfile, re
from pathlib import Path
from xml.etree import ElementTree
import ml_model as m
import numpy as np
import pandas as pd

class Project(unittest.TestCase):
    def test_cutoff(self):
        raw=m.make_synthetic_data(days=21)
        before=m.design(m.features(raw).tail(24))
        raw.loc[raw.index[-30:],'demand_mw']=99999
        raw.loc[raw.index[-30:],'humidity']=99999
        pd.testing.assert_frame_equal(before,m.design(m.features(raw).tail(24)))
        self.assertEqual(before.recent.iloc[18],raw.demand_mw.iloc[-54])
        self.assertEqual(before.recent.iloc[17],raw.demand_mw.iloc[-31])

    def test_fallback(self):
        raw=m.make_synthetic_data(days=21).drop(index=456-24)
        raw['tmax_forecast']=np.nan
        day=m.features(raw).tail(24)
        self.assertTrue(np.isfinite(m.design(day)).all().all())
        self.assertEqual(m.predict_day(None,day)[1],'Historical fallback')

    def test_files(self):
        data=m.read_outputs(m.OUT)
        for i,r in enumerate(data['forecast']):
            self.assertEqual(i,r['hour'])
            self.assertAlmostEqual(r['purchase_mw'],r['forecast_mw']*(1.07 if 7<=i<=10 or 18<=i<=22 else 1.05))
        with tempfile.TemporaryDirectory() as t:
            with self.assertRaises(FileNotFoundError):m.read_outputs(Path(t))
        with m.locked(),self.assertRaises(BlockingIOError):
            with m.locked():pass

    def test_metrics(self):
        df=m.features(m.make_synthetic_data())
        x=m.design(df)
        model=m.ridge().fit(x.iloc[:-726],df.demand_mw.iloc[:-726])
        pred=model.predict(x.tail(720))
        y=df.demand_mw.tail(720).to_numpy()
        e=pred-y
        ep=e.reshape(30,24)[:,[7,8,9,10,18,19,20,21,22]]
        vals=[abs(e).mean(),np.sqrt((e**2).mean()),100*abs(e/y).mean(),abs(ep).mean(),ep.mean()]
        np.testing.assert_allclose(vals,list(m.read_outputs(m.OUT)['metrics']['Ridge'].values()))
        np.testing.assert_allclose(pred[-24:],pd.read_csv(m.OUT/'test_day_predictions.csv').predicted_mw,atol=.00051)

    def test_docs(self):
        with zipfile.ZipFile(next(m.OUT.glob('*.pptx'))) as z:
            self.assertIsNone(z.testzip())
            self.assertEqual(sum(bool(re.fullmatch(r'ppt/slides/slide\d+.xml',s)) for s in z.namelist()),11)
            for s in z.namelist():
                if s.endswith(('.xml','.rels')):ElementTree.fromstring(z.read(s))
        self.assertEqual(len(re.findall(rb'/Type /Page\b',next(m.OUT.glob('*.pdf')).read_bytes())),10)

    def test_api(self):
        try:from app import app
        except ModuleNotFoundError as exc:
            if exc.name=='flask':self.skipTest('Flask unavailable')
            raise
        c=app.test_client()
        for path in ['/','/api/forecast','/api/test-day','/api/metrics','/api/download']:
            self.assertEqual(c.get(path).status_code,200)
        self.assertEqual(c.get('/api/download').data,(m.OUT/'forecast_tomorrow.csv').read_bytes())
        with m.locked():self.assertEqual(c.post('/api/generate').status_code,409)
        self.assertEqual(len(c.post('/api/generate').json['forecast']),24)
