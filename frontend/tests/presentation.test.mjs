import {test} from 'node:test';
import assert from 'node:assert/strict';
import {chartPresentation,blendedText} from '../src/chartPresentation.ts';
import {compareTableText} from '../src/tableUtils.ts';
test('matrix preserves values and sectors; point labels hidden; readable sector labels',()=>{
 const raw={series:[{type:'scatter',data:[{value:[10,20]}],label:{show:true},markArea:{data:[[{name:'Сектор'},{}]],label:{color:'#fff'}}}]};
 const out=chartPresentation(raw,400).option;assert.deepEqual(out.series[0].data,raw.series[0].data);assert.deepEqual(out.series[0].markArea.data,raw.series[0].markArea.data);assert.equal(out.series[0].markArea.label.color,'#334155');assert.equal(out.series[0].label.show,false);assert.equal(raw.series[0].label.show,true);
});
test('wrap long category labels without loss and increase chart height',()=>{const name='Очень длинная характеристика туристического объекта с дополнительным пояснением';const a=chartPresentation({yAxis:{type:'category',data:[name],axisLabel:{width:100,overflow:'truncate'}},series:[]},80);assert.equal(a.option.yAxis.axisLabel.formatter(name).replace(/\s/g,''),name.replace(/\s/g,''));assert.ok(a.height>80)});
test('numeric and text table sorting; missing last in both directions',()=>{assert.ok(compareTableText('1 234,50%','20,00%',true)>0);assert.ok(compareTableText('−5,00','0,00',true)<0);assert.ok(compareTableText('—','20',false)>0);assert.ok(compareTableText('А','Б',true)<0)});
test('heat cells choose contrasting text for light and dark backgrounds',()=>{assert.equal(blendedText([59,130,246],.1),'#000000');assert.equal(blendedText([0,0,0],.95),'#FFFFFF')});

test('tooltip text escapes HTML and attributes without changing normal Russian text',async()=>{
 const {escapeTooltipText}=await import('../src/chartPresentation.ts');
 assert.equal(escapeTooltipText('<img src=x onerror="alert(1)">&'), '&lt;img src=x onerror=&quot;alert(1)&quot;&gt;&amp;');
 assert.equal(escapeTooltipText('Оленьи ручьи'),'Оленьи ручьи');
});
