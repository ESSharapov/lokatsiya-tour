export type ReviewKPI={reviews:number,positive:number,negative:number,neutral:number,mixed:number,negative_percent:number|null};
export type AspectRow={name:string,total:number,positive:number,neutral:number,negative:number,negative_percent:number|null};
export type ComparisonRow={name:string,a_negative_percent:number|null,b_negative_percent:number|null,delta_pp:number|null};
export const fmt=(v:number|null|undefined,d=0)=>v==null?'—':v.toLocaleString('ru-RU',{maximumFractionDigits:d});
export const percent=(v:number|null|undefined)=>v==null?'—':v.toLocaleString('ru-RU',{minimumFractionDigits:2,maximumFractionDigits:2});
export const signed=(v:number)=>`${v>0?'+':''}${percent(v)}`;

// Explicit line breaks plus a non-truncating axis prevent hidden names even on long labels.
export function wrapLabel(s:string,width=29){
 const lines:string[]=[];let line='';
 for(const word of s.split(/\s+/)){
  if(line&&line.length+1+word.length>width){lines.push(line);line=''}
  if(word.length>width){if(line){lines.push(line);line=''};for(let i=0;i<word.length;i+=width){const chunk=word.slice(i,i+width);if(chunk.length===width)lines.push(chunk);else line=chunk}}
  else line+=(line?' ':'')+word;
 }
 if(line)lines.push(line);return lines.join('\n');
}

export function splitComparisonRows(comparison:ComparisonRow[]){
 const changes=comparison.filter(r=>r.delta_pp!=null&&r.delta_pp!==0).sort((a,b)=>a.delta_pp!-b.delta_pp!);
 return {changes,missing:comparison.filter(r=>r.delta_pp==null).length,zeros:comparison.filter(r=>r.delta_pp===0).length};
}
