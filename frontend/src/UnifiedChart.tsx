import type {ComponentProps,CSSProperties} from 'react';
import ReactECharts from 'echarts-for-react';
import {chartPresentation} from './chartPresentation';
type Props=ComponentProps<typeof ReactECharts>;
export default function UnifiedChart(props:Props){
 const {option,height}=chartPresentation(props.option,props.style?.height);
 const grid=option.grid;const minWidth=Math.max(typeof props.style?.minWidth==='number'?props.style.minWidth:0,typeof grid?.left==='number'&&grid.left>=95?grid.left+(typeof grid.right==='number'?grid.right:30)+190:320);
 return <div className="unified-chart-scroll" style={{minHeight:height as CSSProperties['minHeight']}}><ReactECharts {...props} option={option} style={{...props.style,minWidth,height:height as CSSProperties['height'],minHeight:height as CSSProperties['minHeight']}}/></div>;
}
