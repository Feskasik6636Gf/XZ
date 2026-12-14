// Approved portrait, in drawing units. Geometry is shared, face canvases and shadow controls are per Char.
import * as T from 'three';
const pi=Math.PI, ink='#210f19';
const swatches={skin:'#fae6e8',pink:'#dc8995',hair:'#78312c',deep:'#48151e',tuft:'#89352a'};
type Part={geometry:T.BufferGeometry; key:string};
const parts: Part[]=[];
function mesh(g:T.Group,geo:T.BufferGeometry,c:string,w=3,edge=ink){
 const m=new T.Mesh(geo,placeholder); g.add(m); m.name=c; return m;
}
const placeholder=new T.MeshBasicMaterial();
function group(parent,name,x=0,y=0,z=0){
 let g=new T.Group();g.name=name;g.position.set(x,-y,z);parent.add(g);return g
}
function oval(g,c,x,y,z,a,b,d,w=0,rz=0){
 const m=mesh(g,new T.SphereGeometry(1,36,24).scale(a,b,d),c,w);
 m.position.set(x,-y,z);m.rotation.z=rz;return m;
}
function spline(rows,steps=5){
 const out=[];
 for(let j=0;j<rows.length-1;j++){
 const a=rows[Math.max(j-1,0)],b=rows[j],c=rows[j+1],d=rows[Math.min(rows.length-1,j+2)];
 for(let s=0;s<steps;s++){let t=s/steps;
 out.push(b.map((v,i)=>v+.5*t*((c[i]-a[i])+t*((2*a[i]-5*v+4*c[i]-d[i])+t*(-a[i]+3*v-3*c[i]+d[i])))))}
 }out.push(rows.at(-1));return out
}
function rings(g,c,rows,func,w,edge,segments=40){
 let verts=[],f=[];
 rows.forEach((r,i)=>{for(let j=0;j<segments;j++){
 let [x,y,z]=func(r,i,2*pi*j/segments);verts.push(x,-y,z);
 let a=i*segments+j,b=i*segments+(j+1)%segments;
 if(i)f.push(a-segments,a,b,b,b-segments,a-segments)
 }});
 const last=(rows.length-1)*segments;
 for(let j=1;j<segments-1;j++) f.push(0,j,j+1,last,last+j+1,last+j);
 let geo=new T.BufferGeometry();
 geo.setAttribute('position',new T.Float32BufferAttribute(verts,3));geo.setIndex(f.reverse());geo.computeVertexNormals();return mesh(g,geo,c,w,edge)
}
// Profiles ordered from crown to ground. Each row is y, radius x, radius z, x, z.
function loft(g,c,rows,w=3,edge=ink,power=1){
 let pow=n=>Math.sign(n)*Math.pow(Math.abs(n),power);
 return rings(g,c,spline(rows.map(([y,a,b,x=0,z=0])=>[y,a,b,x,z]),4),([y,a,b,x,z],i,t)=>[x+Math.max(.0001,a)*pow(Math.cos(t)),y,z+Math.max(.0001,b)*pow(Math.sin(t))],w,edge)
}
function wave(g,c,points,w=2.5,edge='#32131b',axis=0){
 let rows=spline(points.map(([x,y,z,r,d=r])=>[x,y,z,r,d]),7);
 const lock=rings(g,c,rows,([x,y,z,r,d],i,t)=>{
 let prev=rows[Math.max(0,i-1)],next=rows[Math.min(rows.length-1,i+1)];
 let a=Math.atan2(next[1]-prev[1],next[axis]-prev[axis]),s=Math.sin(a),k=Math.cos(a);
 let u=Math.max(.15,r)*Math.cos(t),v=Math.max(.15,d)*Math.sin(t);
 return axis===0?[x+u*s,y-u*k,z+v]:[x-v,y-u*k,z+u*s]
 },w,edge,32);
 // Local coordinates along the curl and around its cross-section drive the painted strokes.
 const field:number[]=[];
 for(let i=0;i<rows.length;i++)for(let j=0;j<32;j++){
   const angle=pi*j/16;
   field.push(i/(rows.length-1),Math.cos(angle),Math.sin(angle));
 }
 lock.geometry.setAttribute('aRest',new T.Float32BufferAttribute(field,3));
 return lock;
}
function sculpt(){
 const g=new T.Group();
 loft(g,'skin',[[133,2,2],[144,54,49],[175,81,74],[215,89,85,0,2],[251,87,84,0,5],[280,81,78,0,7],[304,67,63,0,9],[323,46,46,0,10],[335,23,25,0,10],[338,.5,.5,0,10]],4.3);
 const hair=group(g,'Hair');
 loft(hair,'deep',[[109,1,1,0,-13],[121,63,55,0,-16],[159,98,84,0,-21],[211,113,90,0,-27],[261,106,78,0,-32],[303,80,58,0,-36],[329,44,40,0,-41],[337,1,1,0,-44]],3.6);
 oval(hair,'hair',-2,189,-38,108,78,88,2.8);
 for(const s of [-1,1]){
 oval(g,'skin',s*85,265,7,17,23,12,2.7,-s*.2);
 oval(g,'pink',s*91,265,15,7.5,13,5,0,-s*.24);
 const lock=(arr,col='hair',w=2.6)=>wave(hair,col,arr.map(([x,...r])=>[x*s,...r]),w);
 lock([[30,219,-75,9],[64,243,-73,37,35],[83,281,-58,29,28],[76,306,-47,16],[90,309,-44,.55]],'deep');
 lock([[15,249,-75,4],[31,289,-67,34,32],[38,312,-58,19],[28,334,-44,.4]],'deep',2);
 lock([[74,188,-36,9],[96,219,-29,31,40],[112,252,-21,20,29],[132,251,-17,.4]],'deep');
 lock([[41,170,-57,6],[77,190,-64,39,40],[104,220,-60,27,30],[127,224,-47,14],[139,205,-39,.4]]);
 lock([[2,166,-62,13],[50,157,-72,36,39],[85,168,-69,24,28],[106,165,-52,13],[117,156,-47,6],[119,146,-41,.4]],'hair',2.3);
 lock([[68,172,22,9],[89,198,19,23,31],[87,230,30,15,20],[81,251,42,10,14],[83,262,47,5,7],[89,269,49,.6]],'deep',2.1);
 }
 // Side-swept temples and the long lock above the left brow.
 wave(hair,'hair',[[23,167,46,11],[58,164,54,28,32],[84,186,49,34,41],[99,210,43,29,36],[119,222,38,18,22],[135,220,30,8,9],[143,205,27,.45]],3);
 wave(hair,'hair',[[-17,163,42,16],[-60,169,50,41,38],[-87,197,42,38,46],[-105,214,31,27,34],[-125,222,29,17,21],[-139,215,26,7,10],[-144,202,25,.55]],3);
 wave(hair,'tuft',[[40,174,82,.7],[40,148,77,21,22],[18,132,71,33,36],[-24,136,68,38,44],[-55,155,66,37,40],[-82,174,62,26,34],[-101,174,53,18,26],[-116,158,44,10],[-119,135,42,.5]],3.2);
 wave(hair,'hair',[[35,170,80,1],[23,146,93,19,21],[-8,143,97,23,25],[-25,163,97,20,23],[-25,192,95,12,17],[-11,213,97,.4]],2);
 wave(hair,'tuft',[[28,166,72,2],[35,144,63,14,17],[29,121,49,12],[19,100,40,8],[42,103,35,9],[61,89,10,10],[61,68,1,8],[47,52,5,5],[27,48,18,3.4],[13,56,33,.25]],3.1,ink);
 
 // Secondary temple waves, kept clear of the brows even on a worried expression.
 wave(hair,'hair',[[-9,131,76,1],[-35,147,94,13,14],[-50,169,92,20,20],[-61,191,86,18,21],[-79,202,79,11,15],[-96,199,69,1]]);
 wave(hair,'deep',[[-63,192,51,2],[-80,212,64,15,18],[-99,232,56,13,17],[-119,240,44,6,10],[-130,235,39,.4]]);
 wave(hair,'hair',[[29,173,72,1],[49,158,77,12,14],[70,167,81,17,18],[82,191,77,17,17],[96,205,71,10,12],[111,205,56,.5]]);
 wave(hair,'hair',[[66,196,61,1],[80,218,65,13,13],[99,236,56,15,17],[118,239,45,8,11],[129,231,34,.5]]);
 wave(hair,'tuft',[[12,140,34,1],[45,132,39,12,11],[72,140,31,10,14],[90,142,20,6],[98,134,15,.4]]);
 g.updateMatrixWorld(true);
 g.traverse(o=>{
   if(!(o instanceof T.Mesh))return;
   const geometry=o.geometry.applyMatrix4(o.matrixWorld);
   geometry.translate(0,232,0).scale(.00212,.00212,.00212);
   parts.push({geometry,key:o.name});
 });
}
// Use only the front triangles of the identical curved surface. Never project a face through the back.
function makeDecal(src:T.BufferGeometry){
 const geo=src.clone(), pos=geo.getAttribute('position'), uv:number[]=[], idx:number[]=[];
 for(let i=0;i<pos.count;i++){
   const x=pos.getX(i)/.00212,y=232-pos.getY(i)/.00212;
   uv.push(.5+x/204.8,1-(y-158)/204.8);
 }
 const a=geo.index.array;
 for(let i=0;i<a.length;i+=3)if([a[i],a[i+1],a[i+2]].every(j=>pos.getZ(j)>.018))idx.push(a[i],a[i+1],a[i+2]);
 geo.setIndex(idx);geo.setAttribute('uv',new T.Float32BufferAttribute(uv,2));return geo;
}
let decal:T.BufferGeometry;
function chestnut(mat:T.Material){
 const prior=mat.onBeforeCompile,key=mat.customProgramCacheKey();
 mat.customProgramCacheKey=()=>key+'-locks';
 mat.onBeforeCompile=(shader,r)=>{
  prior.call(mat,shader,r);
  shader.fragmentShader=shader.fragmentShader.replace('#include <color_fragment>',`
    #include <color_fragment>
    float u=vRest.x, v=vRest.y, front=abs(vRest.z);
    float a=sin(3.14159*u);
    float sw=v+.18*sin(5.*u-.6);
    float lit=1.-smoothstep(.0,.22,abs(u-.44)+.1*sw);
    float soft=.68+.34*front+.12*a;
    float streak=.0;
    for(int i=0;i<5;i++){
       float t=float(i);
       float d=sw-(t-2.)*.34-.06*sin(9.*u+t*2.);
       float l=.24+.13*cos(t*4.3);
       float x=1.-abs(u-.26-.12*t)/l;
       streak+=1.-smoothstep(.0,.026,abs(d)-.021*max(0.,x)+max(0.,-x));
    }
    float f=abs(sw-.12);
    float shine=1.-smoothstep(.0,.022,abs(u-.42-.055*sw)-max(.0,.068+.032*sin(sw*18.)-.125*f));
    float group=smoothstep(.06,.22,front)*smoothstep(.12,.24,u)*(1.-smoothstep(.82,.97,u));
    vec3 copper=vec3(.77,.215,.112);
    diffuseColor.rgb=mix(diffuseColor.rgb,diffuseColor.rgb*soft,group);
    diffuseColor.rgb=mix(diffuseColor.rgb,copper,(shine*.33+.085*lit)*group);
    diffuseColor.rgb*=1.-.43*streak*group;
  `);
 };
 return mat;
}
export function hoodieHead(group:T.Group,skin:T.Material,face:T.Material,make:(color:string)=>T.Material,hull:T.Material){
 if(!parts.length){sculpt();decal=makeDecal(parts[0].geometry)}
 const mats=new Map<string,T.Material>([['skin',skin]]);
 for(const {key,geometry} of parts){
   if(!mats.has(key))mats.set(key,key==='pink'?make(swatches[key]):chestnut(make(swatches[key])));
   if(!geometry.hasAttribute('aRest'))geometry.setAttribute('aRest',new T.Float32BufferAttribute(new Float32Array(3*geometry.getAttribute('position').count),3));
   const obj=new T.Mesh(geometry,mats.get(key));obj.name='hero/'+key;
   obj.receiveShadow=true;obj.castShadow=true;group.add(obj);
 }
 // A hull also registers this separate root with the pipeline's character and impact passes.
 group.add(new T.Mesh(parts[0].geometry,hull));
 group.userData.impactLight=true;
 const fm=new T.Mesh(decal,face);fm.layers.set(1);fm.renderOrder=5;group.add(fm);
}


// The approved hood, drawstrings, front pouch and ribbing, deformed by the UBC skeleton.
// Build an extended sleeve in bind pose, then blend its elbow between upperarm and lowerarm.
import type {Rig} from './cast';
const V=(x:number,y:number,z:number)=>new T.Vector3(x,y,z);
function line(g,c,points,r=2,w=0,edge=ink){
 const curve=new T.CatmullRomCurve3(points.map(([x,y,z])=>V(x,-y,z)));
 const m=mesh(g,new T.TubeGeometry(curve,Math.max(10,points.length*4),r,12,false),c,w,edge);
 for(let p of [points[0],points.at(-1)])oval(g,c,p[0],p[1],p[2],r,r,r,w);
 return m
}

export function fitHoodie(rig:Rig,red:string,trim:string,white:string,add:(g:T.BufferGeometry,c:string)=>void){
 const g=new T.Group();
loft(g,'red',[[361,14,14],[369,42,31],[383,60,36],[411,61,40],[456,56,39],[512,55,40],[546,63,43],[566,68,46],[580,63,43],[589,53,38]],3.7,ink,.86);
 loft(g,'hem',[[578,54,37],[588,56,39],[604,55,39],[609,51,37]],3.3,ink,.85);
 // Folded hood behind the neck
 loft(g,'red',[[345,25,8,0,-26],[349,49,19,0,-28],[363,62,26,0,-30],[384,60,30,0,-33],[402,50,30,0,-37],[421,36,26,0,-43],[435,18,15,0,-50],[438,2,2,0,-52]],3.4);
 wave(g,'hem',[[-46,373,-50,1],[-20,381,-58,5,3],[5,382,-60,6,3],[28,379,-56,4,3],[44,373,-51,.1]],0);
 for(const s of [-1,1]){
 wave(g,'red',[[s*23,353,-21,7,11],[s*42,357,-12,12,24],[s*48,370,8,14,25],[s*35,377,25,13,19],[s*15,389,35,10,13],[0,399,46,1,3]],2.6);
 oval(g,'#78182a',s*18,394,39,5,5.5,2,0);
 line(g,'white',[[s*18,394,41],[s*18,417,44],[s*20,454,44],[s*19,466,44]],2.45,1.05,'#682130');
 oval(g,'white',s*20,454,44,3.75,5.5,3.7,1);
 }
 // Front pouch
 loft(g,'red',[[515,32,5,0,36],[519,33,7,0,36],[542,41,10,0,36],[561,54,14,0,35],[575,51,14,0,34],[584,40,10,0,34],[586,25,6,0,34]],1.25,'#8c1826',.63);
 for(const s of [-1,1]){
 line(g,'#811524',[[s*32,516,36],[s*37,535,36],[s*45,550,36],[s*53,560,37]],1.35);
 }

 const idx=rig.bd.idx;
 const at=(name:string)=>new T.Vector3().setFromMatrixPosition(rig.M1[idx[name]]);
 const lean = rig.shape.thick?.farm === 0.74 ? 0.92 : 1;
 const upper=at('neck_01').y+.039, lower=at('pelvis').y-.010;
 const palette={red,hem:trim,white};
 const bones=['pelvis','spine_01','spine_02','spine_03'];
 const row=bones.map(n=>at(n).y);
 function bind(geo:T.BufferGeometry,arm=''){
   const pos=geo.getAttribute('position'),weights=[],indices=[];
   for(let i=0;i<pos.count;i++){
     const y=pos.getY(i);
     if(arm){
       const u='upperarm_'+arm,f='lowerarm_'+arm;
       const e=at(f).x;
       const t=T.MathUtils.smoothstep(Math.abs(pos.getX(i)),Math.abs(e)-.07,Math.abs(e)+.07);
       indices.push(idx[u],idx[f],0,0);weights.push(1-t,t,0,0);
     }else{
       let j=0;while(j<2&&y>row[j+1])j++;
       const t=T.MathUtils.smoothstep(y,row[j],row[j+1]);
       indices.push(idx[bones[j]],idx[bones[j+1]],0,0);weights.push(1-t,t,0,0);
     }
   }
   geo.setAttribute('aRest',pos.clone());
   geo.setAttribute('skinIndex',new T.Uint16BufferAttribute(indices,4));
   geo.setAttribute('skinWeight',new T.Float32BufferAttribute(weights,4));
 }
 g.updateMatrixWorld(true);
 g.traverse(o=>{
   if(!(o instanceof T.Mesh))return;
   const geo=o.geometry.applyMatrix4(o.matrixWorld);
   geo.translate(0,345,0).scale(.00303*lean,(upper-lower)/264,.00322*lean).translate(0,upper,-.018);
   bind(geo); add(geo,palette[o.name]??o.name);
 });
 const n=at('neck_01'),h=at('Head');
 const neck=loft(new T.Group(),'skin',[[-.09,.049,.049],[-.045,.035,.037],[.04,.036,.037],[.09,.046,.047]],0);
 const mid=n.clone().lerp(h,.36);
 neck.geometry.translate(mid.x,mid.y,mid.z);bind(neck.geometry);
 const sk=neck.geometry.getAttribute('skinIndex'),sw=neck.geometry.getAttribute('skinWeight');
 for(let i=0;i<sk.count;i++){
    const k=T.MathUtils.smoothstep(neck.geometry.getAttribute('position').getY(i),n.y-.045,n.y+.045);
    sk.setXYZW(i,idx.spine_03,idx.neck_01,0,0);sw.setXYZW(i,1-k,k,0,0);
 }
 neck.geometry.userData.neck = true;add(neck.geometry,'#fae6e8');
 for(const side of ['l','r']){
   const a=at('upperarm_'+side),c=at('hand_'+side);
   const len=a.distanceTo(c);
   const temp=new T.Group();
   const sleeve=loft(temp,'red',[[-.122,.015,.015],[-.091,.065,.075],[-.05,.082,.092],[.01,.082,.088],[.12,.073,.079],[.245,.071,.075],[.355,.082,.084],[len-.095,.088,.088],[len-.068,.079,.078],[len-.049,.058,.057]],0);
   const cuff=loft(temp,'hem',[[len-.067,.056,.055],[len-.056,.061,.058],[len-.006,.056,.055],[len+.003,.051,.051]],0);
   const q=new T.Quaternion().setFromUnitVectors(V(0,-1,0),c.clone().sub(a).normalize());
   for(const m of [sleeve,cuff]){
     const geo=m.geometry.scale(lean,1,lean).applyQuaternion(q).translate(a.x,a.y,a.z);
     bind(geo,side);add(geo,m===sleeve?red:trim);
   }
 }
}
