import {wrapLabel} from './comparisonUtils.ts';
export function escapeTooltipText(value:unknown){return String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]!))}
export const EMPTY_TEXT='Нет данных в выбранной выборке';
export function contrastText(rgb:number[]){const c=rgb.map(v=>{const s=v/255;return s<=.04045?s/12.92:((s+.055)/1.055)**2.4});const l=.2126*c[0]+.7152*c[1]+.0722*c[2];return l>.179?'#000000':'#FFFFFF'}
export function blendedText(rgb:number[],alpha:number){return contrastText(rgb.map(v=>255+(v-255)*alpha))}
export function chartPresentation(option:Record<string,unknown>,height:unknown){
 // The charts here use a single axis object and a series array. Leave other options intact.
 const out={...option} as Record<string,any>;
 const series=Array.isArray(out.series)?out.series:[];
 out.tooltip=out.tooltip?{confine:true,...out.tooltip}:out.tooltip;
 const axis=out.yAxis;
 let minHeight=typeof height==='number'?height:0;
 if(axis?.type==='category'&&axis.axisLabel?.overflow==='truncate'){
  const width=axis.axisLabel.width??180,chars=Math.max(14,Math.floor(width/7.4));
  out.yAxis={...axis,axisLabel:{...axis.axisLabel,overflow:'break',interval:0,lineHeight:14,formatter:(v:string)=>wrapLabel(v,chars)}};
  const names:Array<string>=axis.data??[];
  const row=Math.max(28,...names.map(v=>wrapLabel(String(v),chars).split('\n').length*14+12));
  minHeight=Math.max(minHeight,names.length*row+85);
 }
 out.series=series.map(s=>{
  if(s.type==='scatter')return {...s,label:{...s.label,show:false},emphasis:{...s.emphasis,label:{...s.emphasis?.label,show:false}},markArea:s.markArea?{...s.markArea,label:{...s.markArea.label,color:'#334155',fontWeight:'bold',fontSize:11}}:s.markArea};
  if(s.type==='heatmap')return {...s,label:{...s.label,color:'#111827',textBorderColor:'#FFFFFF',textBorderWidth:3}};
  return s.label?.show?{...s,labelLayout:{hideOverlap:true,...s.labelLayout}}:s;
 });
 return {option:out,height:minHeight||height};
}
