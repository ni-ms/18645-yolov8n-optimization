import fs from 'node:fs/promises';
import path from 'node:path';
import {createRequire} from 'node:module';
import {fileURLToPath,pathToFileURL} from 'node:url';
import {createHash} from 'node:crypto';
const ROOT=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..','.project');
const SKILL=process.env.P2_PRESENTATIONS_SKILL_DIR;
if(!SKILL) throw new Error('Set P2_PRESENTATIONS_SKILL_DIR to the installed presentation skill directory.');
const moduleBase=process.env.RUNTIME_NODE_MODULES ? path.dirname(path.resolve(process.env.RUNTIME_NODE_MODULES)) : ROOT;
const require=createRequire(path.join(moduleBase,'presentation-runtime.cjs'));
const {Presentation,PresentationFile}=require('@oai/artifact-tool');
const DOCUMENT_PYTHON=process.env.P2_DOCUMENT_PYTHON ?? process.env.PYTHON ?? 'python3';
const {resolvePresentationFont,finalizePresentation,applyPresentationChartFont}=await import(pathToFileURL(path.join(SKILL,'container_tools/artifact_tool_utils.mjs')));
const FONT=resolvePresentationFont({fontFamily:'Helvetica Neue'});
const colors={navy:'#143244',teal:'#246b80',grey:'#596773',amber:'#8a4a18',pale:'#f0f5f6'};
const P=Presentation.create({slideSize:{width:1280,height:720}});
const data=JSON.parse(await fs.readFile(path.join(ROOT,'report/deck_content.json'),'utf8'));
function txt(sl,text,x,y,w,h,size=28,bold=false,color=colors.navy){
 const sh=sl.shapes.add({geometry:'textbox',position:{left:x,top:y,width:w,height:h},fill:'none',line:{fill:'none',width:0}});sh.text=text;sh.text.style={typeface:FONT,fontSize:size,color,bold,verticalAlignment:'top',wrap:true};sh.text.insets=0;return sh;
}
function tab(sl,rows,y=160,h=330,widths){
 const t=sl.tables.add({rows:rows.length,columns:rows[0].length,left:70,top:y,width:1140,height:h,columnWidths:widths??Array(rows[0].length).fill(1140/rows[0].length),values:rows});
 t.borders.assign({fill:'#d9e3e6',width:.6});
 for(let i=0;i<rows.length;i++)for(let j=0;j<rows[0].length;j++){
  const c=t.getCell(i,j);c.fill=i===0?colors.navy:(i%2?colors.pale:'#ffffff');c.text.style={typeface:FONT,fontSize:22,color:i===0?'#ffffff':colors.navy,bold:i===0};
 }
 return t;
}
function lines(sl,items,y=180,gap=75,size=30){items.forEach((s,i)=>txt(sl,s,70,y+i*gap,1138,gap-12,size));}
function evidenceChart(sl,c,alignment=false){
 const ch=sl.charts.add(alignment?'bar':'line',{
  name:alignment?'controlled-alignment':'matched-public-throughput',
  position:{left:65,top:151,width:1150,height:421},
  title:alignment?'Elapsed time at fixed output +0 B':'Matched useful convolution throughput',
  titleTextStyle:{fontSize:24,fill:colors.navy},
  categories:c.categories,
  series:c.series.map(d=>({name:d.name,values:d.values,fill:d.color,line:{style:'solid',fill:d.color,width:2.5},marker:{symbol:alignment?'none':'circle',size:3,fill:d.color}})),
  hasLegend:true,legend:{position:'bottom',overlay:false,textStyle:{fontSize:20,fill:colors.navy}},
  ...(alignment?{barOptions:{direction:'column',grouping:'clustered',gapWidth:90},dataLabels:{showValue:true,position:'outEnd',numberFormatCode:'0.000',textStyle:{fontSize:21,fill:colors.navy}}}:{lineOptions:{grouping:'standard',smooth:false}}),
  xAxis:{title:alignment?'Native kernel':'Shape index, ordered by C, S, O',textStyle:{fontSize:alignment?20:14,fill:colors.grey},majorGridlines:null},
  yAxis:{title:alignment?'Elapsed ms / public call':'Useful GFLOP/s',min:0,max:alignment?2:90,majorUnit:alignment?.5:20,numberFormatCode:alignment?'0.0':'0',textStyle:{fontSize:20,fill:colors.grey},majorGridlines:{style:'solid',fill:'#d9e3e6',width:1}},
  chartFill:'#ffffff',plotAreaFill:'#ffffff'
 });
 applyPresentationChartFont(ch,{fontFamily:FONT});
 txt(sl,c.bottom,70,592,1138,72,25,false,colors.teal);
}
let elapsed=0;
for(let i=0;i<data.length;i++){
 const d=data[i],s=P.slides.add();s.background.fill='#ffffff';
 txt(s,'18-645  PROJECT 2',70,28,780,24,17,true,colors.teal);
 txt(s,d.title,70,i?76:148,1138,i?65:155,i?45:62,true);
 const c=d.content;
 if(d.kind==='cover'){
  txt(s,c.subtitle,70,330,1100,64,34,false,colors.teal);txt(s,c.byline,70,422,1060,142,26);txt(s,c.status,70,605,1120,40,25,true,colors.amber);
 } else if(d.kind==='scope'){
  txt(s,c.equation,70,165,1140,58,37,true,colors.teal);lines(s,c.lines,270,79,28);
 } else if(['machine','tiles','registers','memory','pending','tails'].includes(d.kind)){
  let y=162,h=d.kind==='machine'?335:d.kind==='tiles'?340:d.kind==='registers'?330:d.kind==='pending'?310:315;
  const widths=d.kind==='machine'?[410,250,480]:d.kind==='tiles'?[280,230,270,360]:d.kind==='registers'?[300,420,420]:d.kind==='pending'?[860,280]:d.kind==='tails'?[240,360,540]:[410,250,480];
  tab(s,c.rows,y,h,widths);txt(s,c.bottom,70,y+h+38,1138,118,27,false,d.kind==='pending'?colors.amber:colors.teal);
 } else if(d.kind==='lanes'){
  txt(s,c.equation,70,163,1140,55,35,true,colors.teal);tab(s,c.rows,250,210,[330,230,230,120,230]);lines(s,c.lines,502,50,26);
 } else if(d.kind==='code'){
  txt(s,c.code,70,164,1140,390,29,false);txt(s,c.bottom,70,585,1140,72,27,false,colors.teal);
 } else if(d.kind==='assembly'){
  txt(s,c.code,70,161,1140,244,28);tab(s,c.rows,420,220,[760,380]);
 } else if(d.kind==='packing'){
  tab(s,c.rows,160,300,[300,400,440]);txt(s,c.equation,70,502,1140,140,29,false,colors.teal);
 } else if(d.kind==='graph'){
  lines(s,c.lines,179,79,31);txt(s,c.bottom,70,532,1140,101,29,false,colors.teal);
 } else if(d.kind==='validation'){
  lines(s,c.lines,170,76,30);txt(s,c.bottom,70,510,1140,128,27,false,colors.teal);
 } else if(d.kind==='protocol'){
  lines(s,c.lines,165,67,28);txt(s,c.bottom,70,536,1140,104,27,false,colors.teal);
 } else if(['results_table','comparison_table','tile_results','peak_table'].includes(d.kind)){
  const widths=d.kind==='results_table'?[660,480]:d.kind==='comparison_table'?[670,160,170,140]:d.kind==='tile_results'?[485,225,225,205]:[440,340,360];
  tab(s,c.rows,162,340,widths);txt(s,c.bottom,70,540,1138,116,26,false,colors.teal);
 } else if(d.kind==='performance_chart'||d.kind==='alignment_chart'){
  evidenceChart(s,c,d.kind==='alignment_chart');
 } else if(d.kind==='conclusions'){
  lines(s,c.lines,180,83,31);
 }
 if(i!==0){txt(s,'Nikhil Sharma  -  YOLOv8n FP32 pointwise convolution',70,678,1080,21,16,false,colors.grey);}
 txt(s,String(i+1),1175,678,35,24,18,false,colors.grey);
 const end=elapsed+d.seconds;
 s.speakerNotes.text=`Timing ${Math.floor(elapsed/60)}:${String(elapsed%60).padStart(2,'0')} to ${Math.floor(end/60)}:${String(end%60).padStart(2,'0')} (${d.seconds} seconds)\n\n${d.notes}\n\nSources: ${d.sources}`;
 elapsed=end;
}
const revision=Date.now().toString();
const staging=path.join(ROOT,'build/presentation/local-refresh-'+revision);await fs.mkdir(staging,{recursive:true});
const cand=path.join(staging,'candidate.pptx');await (await PresentationFile.exportPptx(P)).save(cand);
const qa=path.join(ROOT,'build/qa/slides');await fs.mkdir(qa,{recursive:true});
for(let i=0;i<P.slides.items.length;i++){
 const blob=await P.export({slide:P.slides.items[i],format:'png',scale:1});await fs.writeFile(path.join(qa,`slide-${String(i+1).padStart(2,'0')}.png`),new Uint8Array(await blob.arrayBuffer()));
}
const FINAL=path.join(ROOT,process.env.P2_SLIDES_OUTPUT ?? 'report/generated/slides/presentation.pptx');
const referencePath=path.join(ROOT,'report/generated/slides/presentation.pptx');
const referenceSha256=createHash('sha256').update(await fs.readFile(referencePath)).digest('hex');
const validated=path.join(ROOT,'report/generated/slides/.validated/project2_implementation-'+revision+'.pptx');await fs.mkdir(path.dirname(validated),{recursive:true});
const tableOwners=[3,4,5,6,8,9,10,11,13,16,17,19],chartOwners=[15,18];
const receiptPath=path.join(staging,'validation.json');
const result=await finalizePresentation({workspaceDir:ROOT,candidatePath:cand,finalPath:validated,pythonExecutable:DOCUMENT_PYTHON,integrityValidatorPath:path.join(SKILL,'container_tools/inspect_presentation_package_integrity.py'),layoutValidatorPath:path.join(SKILL,'container_tools/inspect_presentation_layout_geometry.py'),layoutArgs:['--expected-slide-size-emu','12192000,6858000','--validate-bullet-geometry','--validate-heading-fit','--cover-role','cover',...tableOwners.flatMap(n=>['--require-native-table-slide',String(n)])],requiredNativeTableOwnerSlides:tableOwners,requiredNativeChartOwnerSlides:chartOwners,materializeLiteralChartWorkbooks:true,fontPolicy:{basis:'reference',families:[FONT],referencePath,referenceSha256},verifyArtifactToolImport:true,receiptPath,explicitTotalSlideCount:data.length});
await fs.copyFile(validated,FINAL);
await fs.copyFile(receiptPath,path.join(ROOT,'build/presentation',path.basename(FINAL)+'.validation.json'));
console.log(JSON.stringify({font:FONT,elapsed,result}));
