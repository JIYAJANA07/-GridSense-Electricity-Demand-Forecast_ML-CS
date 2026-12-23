const $=s=>document.querySelector(s);
const pages=['Overview','Demand Forecast','Model Evaluation','Risk & Decision Plan','About Project'];
const routes=['overview','forecast','evaluation','risk','about'];
const icons=['M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z','M2 13h5l3-9 4 16 3-7h5','M4 20V9m8 11V4m8 16v-7','M12 2l9 4v6q-1 6-9 10Q4 18 3 12V6z M8 12l3 3 5-6','M12 22a10 10 0 1 1 .01 0 M12 11v6m0-10v1'];
$('nav').innerHTML=pages.map((p,i)=>`<a href="#${routes[i]}"><svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"><path d="${icons[i]}"/></svg>${p}</a>`).join('');
const hour=h=>String(h).padStart(2,'0')+':00';
const cards=items=>'<div class="grid">'+items.map(([title,body])=>`<article><h3>${title}</h3><p>${body}</p></article>`).join('')+'</div>';
const table=(heads,rows)=>`<div class="scroll"><table><thead><tr>${heads.map(h=>'<th>'+h+'</th>').join('')}</tr></thead><tbody>${rows.map(row=>'<tr>'+row.map(v=>'<td>'+v+'</td>').join('')+'</tr>').join('')}</tbody></table></div>`;
let data,busy=false;
function overview(){
 const f=data.forecast,m=data.metrics.Ridge;
 const sorted=[...f].sort((a,b)=>a.forecast_mw-b.forecast_mw),lo=sorted[0],hi=sorted[23];
 const stats=[['Maximum demand',hi.forecast_mw,'MW'],['Minimum demand',lo.forecast_mw,'MW'],['Peak demand hour',hour(hi.hour),''],['Purchase at peak',hi.purchase_mw,'MW'],['Ridge · MAE',m.MAE.toFixed(2),'MW'],['Ridge · MAPE',m.MAPE.toFixed(2),'%']];
 return '<div class="grid stats">'+stats.map(([k,v,u])=>`<article class="stat">${k}<b>${v} <span>${u}</span></b></article>`).join('')+'</div>'+curve(f)+
 `<div class="note">Demand rises from a low of ${lo.forecast_mw} MW at ${hour(lo.hour)} to a daily maximum of ${hi.forecast_mw} MW at ${hour(hi.hour)}. The ${hi.buffer_pct}% allowance at maximum demand adds ${(hi.purchase_mw-hi.forecast_mw).toFixed(3)} MW.</div><a href="#forecast">View hourly plan →</a>`;
}
function forecast(){
 return curve(data.forecast)+curve(data.test,true)+`<article><div class="row"><h2>Hourly purchase plan</h2><a class="download" download href="/api/download">↓ Download CSV</a></div>`+
 table(['Hour','Prediction (MW)','Purchase (MW)','Buffer','Period'],data.forecast.map(r=>[hour(r.hour),r.forecast_mw,r.purchase_mw,r.buffer_pct+'%',data.peaks.includes(r.hour)?'<span class="peak">Peak</span>':'Off-peak']))+'</article>';
}
function evaluation(){
 const metrics=data.metrics,keys=Object.keys(metrics.Ridge),names=Object.keys(metrics);
 return '<article><h2>Validation results</h2><p>Final 30 days in time order for Ridge and Random Forest. The shuffled comparison uses 720 random hours. Units are MW except MAPE (%).</p>'+
 table(['Model',...keys],names.map(n=>[n,...keys.map(k=>metrics[n][k].toFixed(2))]))+
 '<p>MAE averages absolute misses. RMSE gives larger misses more weight. MAPE expresses the miss relative to actual demand. Peak bias averages prediction minus actual during peak hours.</p></article><div class="grid">'+
 keys.map(k=>{const max=Math.max(...names.map(n=>Math.abs(metrics[n][k])),.001);
 return `<article><h3>${k} · ${k==='MAPE'?'%':'MW'}</h3>${names.map((n,i)=>`<p class="row">${n} <b>${metrics[n][k].toFixed(2)}</b></p><i class="bar" style="background:${['#327765','#A3B18A','#D4A373'][i]};width:${100*Math.abs(metrics[n][k])/max}%"></i>`).join('')}${k==='Peak Bias'?'Bar length shows magnitude. Negative means under-prediction.':''}</article>`}).join('')+'</div>'+cards([
 ['Ridge regression','A weighted sum of time, forecast weather and past load. Its coefficients make the direction of each input’s contribution easy to inspect. This transparency motivates the main model.'],
 ['Random Forest','An average of decision trees can capture interactions such as hot evenings. Compare its measured errors before choosing a production model.'],
 ['Regularization and overfitting','Overfitting means learning noise that fails to repeat. Ridge penalizes large squared weights to reduce that risk.'],
 ['Time-based validation','Train on earlier labels, then predict later days using newly available history. Random splits mix seasons and future examples into training and can misrepresent deployment.'],
 ['Data leakage','Using information unavailable at 18:00 would distort the test. Demand after 17:59 is excluded from the issue day. Each Ridge scaler learns only from its own training rows.']]);
}
function risk(){
 return `<article><h2>Purchase calculator</h2><p>Adjust the hourly forecast to see how the illustrative reserve changes.</p><div class="grid"><label>Predicted MW<input id="mw" type="number" min="0" step="any" required value="${data.forecast[0].forecast_mw}"></label><label>Period<select id="period"><option value="peak">Peak</option><option value="off" selected>Off-peak</option></select></label></div><output id="result" aria-live="polite"></output></article>`+cards([
 ['Shortage · under-prediction','Emergency purchases or interrupted supply may follow. The exercise assigns five cost units per missing MWh.'],
 ['Surplus · over-prediction','Unused supply costs one unit per excess MWh. The 5:1 ratio and '+data.buffers.peak+'% / '+data.buffers.off+'% reserves are illustrative, without industry calibration or optimization.'],
 ['Heatwaves','Above 35 °C the model includes extra heat exposure. Review extreme forecasts against comparable hot days and confirm reserve availability.'],
 ['Festivals','Known dates use the holiday flag. For an exceptional event, compare prior similar events and request operator review.'],
 ['Sensor outages','Rebuild the hourly index and use available same-hour averages. Check repaired readings before resuming normal use.'],
 ['Missing history','Use last week or two weeks back if the mean is unavailable. Stop for review if no credible history remains.'],
 ['Missing weather','Use a prior forecast, then 31 °C if none exists. The demo has no live weather feed.'],
 ['Model failure','Invalid next-day predictions trigger a historical baseline. For a separate emergency example, 640 MW × 1.10 = 704 MW. Routine reserves still apply to the displayed baseline.']]);
}
function calculate(value,period,buffers){
 const mw=Number(value),pct=buffers[period],extra=mw*pct/100;
 if(!String(value).trim()||mw<0||!Number.isFinite(mw+extra))return 'Enter a valid non-negative MW value.';
 return `Forecast ${mw} MW · Buffer ${pct}% · Additional ${extra.toFixed(3)} MW · Recommended ${(mw+extra).toFixed(3)} MW`;
}
function about(){
 return '<article><small>CASE STUDY 04</small><h2>GridSense – Electricity Demand Forecasting System</h2><p>Jiya Jana · 150096725167 · Demis Hassabis · Machine Learning Fundamentals</p></article>'+cards([
 ['Problem','A city utility must plan tomorrow’s purchases hour by hour at 18:00, before the full day is observed.'],
 ['Objectives','Limit shortages and unnecessary purchases while keeping the decision understandable.'],
 ['Workflow','Simulate two years, construct cutoff-safe inputs, hold out 30 days, evaluate models and generate 24 hourly recommendations.'],
 ['Feature engineering','Calendar indicators, holiday flags, forecast temperature, degrees above 35 °C, recent and weekly demand, and a seven-day same-hour mean.'],
 ['Algorithms','Standardized Ridge regression is the primary model. A 120-tree Random Forest supplies a nonlinear comparison.'],
 ['Technology','Python, pandas, NumPy, scikit-learn, Matplotlib, Flask, HTML, CSS, JavaScript and interactive SVG charts.'],
 ['Limitations','The fixed simulation repeats on regeneration. Weather is estimated and purchase costs are hypothetical. No live data or tomorrow actuals are shown.'],
 ['Future scope','Validate on utility readings, archived weather forecasts and local events. Backtest reserve policies with measured costs.']]);
}
function render(){
 const i=Math.max(0,routes.indexOf(location.hash.slice(1)));
 document.querySelectorAll('nav a').forEach((a,j)=>a.classList.toggle('active',i===j));
 $('h1').textContent=pages[i];
 $('#meta').textContent=data?data.forecast[0].date+'  ·  '+data.forecast[0].source+'  ·  Results available  ·  18:00 issue':'No validated results loaded';
 $('#page').innerHTML=i===4?about():data?[overview,forecast,evaluation,risk][i]():'';
 if($('#mw')){
  const update=()=>$('#result').textContent=calculate($('#mw').value,$('#period').value,data.buffers);
  $('#mw').oninput=$('#period').onchange=update;
  update();
 }
}
for(const event of ['pointerover','focusin','click'])document.addEventListener(event,e=>{
 if(e.target.matches('.hit'))e.target.closest('article').querySelector('output').textContent=e.target.getAttribute('aria-label');
});
async function load(generate=false){
 if(busy)return;
 busy=true;
 const button=$('#generate');
 button.disabled=true;
 $('#notice').textContent=generate?'Training models and checking 24 hours…':'Loading results…';
 try{
  const response=await fetch(generate?'/api/generate':'/api/forecast',{method:generate?'POST':'GET',cache:'no-store'});
  const payload=await response.json();
  if(!response.ok)throw Error(payload.error||'No results available.');
  data=payload;
  $('#notice').textContent=generate?'Forecast regenerated for the fixed synthetic scenario.':'';
 }catch(e){$('#notice').textContent=(e.message||'Request failed.')+(data?' Showing previous results.':' Try Generate Forecast.');}
 finally{busy=false;button.disabled=false;render();}
}
$('#generate').onclick=()=>load(true);
window.onhashchange=()=>{render();window.scrollTo(0,0)};
render();
load();
