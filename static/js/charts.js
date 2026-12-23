// Accessible SVG line chart. Each hour is a keyboard and pointer target.
function curve(rows,historical=false){
 const series=historical?['actual_mw','predicted_mw']:['forecast_mw','purchase_mw'];
 const labels=historical?['Synthetic actual','Ridge prediction']:['Predicted demand','Recommended purchase'];
 const colors=historical?['#1965b0','#d56612']:['#327765','#bb7532'];
 const top=Math.ceil(Math.max(...rows.flatMap(r=>series.map(k=>r[k])))/100)*100;
 const x=h=>70+h*35, y=v=>295-260*v/top;
 const line=(k,i)=>`<polyline fill="none" stroke="${colors[i]}" stroke-width="3" stroke-dasharray="${i?'8 5':'none'}" points="${rows.map(r=>x(r.hour)+','+y(r[k])).join(' ')}"/>`+
 rows.map(r=>`<circle cx="${x(r.hour)}" cy="${y(r[k])}" r="3" fill="${colors[i]}"/>`).join('');
 const tip=r=>[hour(r.hour),...series.map((k,i)=>labels[i]+' '+r[k]+' MW')].join(' · ');
 return `<article><h2>${historical?'Historical test day':'Next-day demand'} · ${rows[0].date}</h2>
 <div class="legend">${labels.map((l,i)=>`<span><i style="border-color:${colors[i]};border-top-style:${i?'dashed':'solid'}"></i>${l}</span>`).join('')}<span><i style="border:6px solid #e5efde"></i>Peak hours</span></div>
 <div class="scroll"><svg class="plot" viewBox="0 0 910 335" aria-label="Hourly electricity demand in megawatts">
 <text x="12" y="18">MW</text>
 ${[[7,4],[18,5]].map(([h,n])=>`<rect x="${x(h)-17.5}" y="35" width="${35*n}" height="260" fill="#e5efde"/>`).join('')}
 ${Array.from({length:6},(_,i)=>`<path d="M52 ${295-52*i}h840" stroke="#dce4de"/><text x="44" text-anchor="end" y="${300-52*i}">${top*i/5}</text>`).join('')}
 ${series.map(line).join('')}
 ${rows.map(r=>`<text x="${x(r.hour)}" y="320" text-anchor="middle">${hour(r.hour).slice(0,2)}</text><rect class="hit" tabindex="0" aria-label="${tip(r)}" x="${x(r.hour)-17.5}" y="35" width="35" height="260"><title>${tip(r)}</title></rect>`).join('')}
 </svg></div><output class="readout">Hover, tap or focus an hour for MW values</output></article>`;
}
