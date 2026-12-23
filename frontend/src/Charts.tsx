import ReactECharts from 'echarts-for-react';
import type {Overview} from './types';
import {CATEGORY_COLORS} from './types';

export function CategoryPie({categories}:Pick<Overview,'categories'>){
 const data=categories.map(x=>({name:x.name,value:x.count,itemStyle:{color:CATEGORY_COLORS[x.name]||'#BE3205'}}));
 return <ReactECharts style={{height:320,width:'100%'}} option={{animationDuration:350,tooltip:{trigger:'item',formatter:'{b}: {c} ({d}%)'},legend:{orient:'vertical',left:4,top:4,type:'scroll',width:'30%',textStyle:{fontSize:11,color:'#5b6470'},itemWidth:10,itemHeight:10},series:[{type:'pie',radius:'59%',center:['64%','52%'],label:{show:true,position:'outside',formatter:'{d}%',fontSize:12,color:'#1f2937',alignTo:'edge',edgeDistance:6,bleedMargin:3},labelLine:{show:true,length:7,length2:7,smooth:0.35,lineStyle:{width:1}},avoidLabelOverlap:true,data}]}}/>;
}
export function TopChart({top}:Pick<Overview,'top'>){
 const ordered=[...top].reverse();
 return <ReactECharts style={{height:320,width:'100%'}} option={{animationDuration:300,grid:{left:'46%',right:60,top:6,bottom:13,containLabel:false},tooltip:{trigger:'axis',axisPointer:{type:'shadow'}},xAxis:{type:'value',show:false,max:(Math.max(...top.map(t=>t.rating_count),1)*1.13)},yAxis:{type:'category',data:ordered.map(t=>t.object_name),axisLabel:{fontSize:10,color:'#64748b',width:165,overflow:'truncate'},axisTick:{show:false},axisLine:{show:false}},series:[{type:'bar',barMaxWidth:19,barCategoryGap:'25%',data:ordered.map(t=>t.rating_count),itemStyle:{color:'#3B82F6'},label:{show:true,position:'right',fontSize:11,color:'#334155',formatter:(p:{value:number})=>p.value.toLocaleString('ru-RU')}}]}}/>;
}
