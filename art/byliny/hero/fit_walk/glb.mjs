// Чтение glb (узлы, поза привязки, клип) и кватернионы для подгонки ходьбы; без зависимостей.
import fs from 'fs';
export const q = {
  mul(a,b){const[ax,ay,az,aw]=a,[bx,by,bz,bw]=b;return[aw*bx+ax*bw+ay*bz-az*by,aw*by-ax*bz+ay*bw+az*bx,aw*bz+ax*by-ay*bx+az*bw,aw*bw-ax*bx-ay*by-az*bz];},
  inv(a){return[-a[0],-a[1],-a[2],a[3]];},
  norm(a){const l=Math.hypot(...a);return a.map(v=>v/l);},
  axis(ax,rad){const s=Math.sin(rad/2);const n=v.norm(ax);return[n[0]*s,n[1]*s,n[2]*s,Math.cos(rad/2)];},
  rot(a,p){const u=[a[0],a[1],a[2]],w=a[3];const t=v.scale(v.cross(u,p),2);return v.add(v.add(p,v.scale(t,w)),v.cross(u,t));},
  between(f,t){f=v.norm(f);t=v.norm(t);const d=v.dot(f,t);if(d>0.999999)return[0,0,0,1];if(d<-0.999999){let o=v.cross([1,0,0],f);if(v.len(o)<1e-6)o=v.cross([0,1,0],f);return q.axis(o,Math.PI);}const c=v.cross(f,t);return q.norm([c[0],c[1],c[2],1+d]);},
  slerp(a,b,t){let d=a[0]*b[0]+a[1]*b[1]+a[2]*b[2]+a[3]*b[3];if(d<0){b=b.map(x=>-x);d=-d;}if(d>0.9995)return q.norm(a.map((x,i)=>x+(b[i]-x)*t));const th=Math.acos(d),s=Math.sin(th);return a.map((x,i)=>(x*Math.sin((1-t)*th)+b[i]*Math.sin(t*th))/s);},
  fromMat(m){// m row-major 3x3 m[r][c]
    const tr=m[0][0]+m[1][1]+m[2][2];let x,y,z,w;
    if(tr>0){const s=Math.sqrt(tr+1)*2;w=s/4;x=(m[2][1]-m[1][2])/s;y=(m[0][2]-m[2][0])/s;z=(m[1][0]-m[0][1])/s;}
    else if(m[0][0]>m[1][1]&&m[0][0]>m[2][2]){const s=Math.sqrt(1+m[0][0]-m[1][1]-m[2][2])*2;w=(m[2][1]-m[1][2])/s;x=s/4;y=(m[0][1]+m[1][0])/s;z=(m[0][2]+m[2][0])/s;}
    else if(m[1][1]>m[2][2]){const s=Math.sqrt(1+m[1][1]-m[0][0]-m[2][2])*2;w=(m[0][2]-m[2][0])/s;x=(m[0][1]+m[1][0])/s;y=s/4;z=(m[1][2]+m[2][1])/s;}
    else{const s=Math.sqrt(1+m[2][2]-m[0][0]-m[1][1])*2;w=(m[1][0]-m[0][1])/s;x=(m[0][2]+m[2][0])/s;y=(m[1][2]+m[2][1])/s;z=s/4;}
    return q.norm([x,y,z,w]);},
  angle(a,b){const d=Math.abs(a[0]*b[0]+a[1]*b[1]+a[2]*b[2]+a[3]*b[3]);return 2*Math.acos(Math.min(1,d))*180/Math.PI;},
  // engine euler: q = qz*qy*qx ; extraction as turn_after
  toEuler(a){const[x,y,z,w]=a;const m20=2*(x*z-y*w),m21=2*(y*z+x*w),m22=1-2*(x*x+y*y),m10=2*(x*y+z*w),m00=1-2*(y*y+z*z);const D=180/Math.PI;return[Math.atan2(m21,m22)*D,Math.asin(Math.max(-1,Math.min(1,-m20)))*D,Math.atan2(m10,m00)*D];},
  fromEuler(e){const r=e.map(d=>d*Math.PI/180);return q.mul(q.axis([0,0,1],r[2]),q.mul(q.axis([0,1,0],r[1]),q.axis([1,0,0],r[0])));},
};
export const v = {
  add:(a,b)=>a.map((x,i)=>x+b[i]), sub:(a,b)=>a.map((x,i)=>x-b[i]), scale:(a,k)=>a.map(x=>x*k),
  dot:(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2], cross:(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]],
  len:a=>Math.hypot(...a), norm:a=>{const l=Math.hypot(...a);return a.map(x=>x/l);},
};
export function loadGlb(path){
  const b=fs.readFileSync(path);const jl=b.readUInt32LE(12);const j=JSON.parse(b.slice(20,20+jl).toString());
  const binStart=20+jl+8;const bin=b.slice(binStart);
  const acc=i=>{const a=j.accessors[i],bv=j.bufferViews[a.bufferView];const n={SCALAR:1,VEC3:3,VEC4:4,MAT4:16}[a.type];const off=(bv.byteOffset||0)+(a.byteOffset||0);const stride=bv.byteStride||n*4;const out=[];for(let k=0;k<a.count;k++){const e=[];for(let c=0;c<n;c++)e.push(bin.readFloatLE(off+k*stride+c*4));out.push(n===1?e[0]:e);}return out;};
  const parent=new Array(j.nodes.length).fill(-1);j.nodes.forEach((n,i)=>(n.children||[]).forEach(c=>parent[c]=i));
  const names=j.nodes.map(n=>n.name);
  const rest=j.nodes.map(n=>({t:n.translation||[0,0,0],r:n.rotation||[0,0,0,1],s:n.scale||[1,1,1]}));
  const skin=j.skins[0];const ibm=acc(skin.inverseBindMatrices);
  const bind={};skin.joints.forEach((jn,k)=>{bind[jn]=ibm[k];});
  const anim=j.animations[0];const ch={};
  for(const c of anim.channels){const s=anim.samplers[c.sampler];(ch[c.target.node]??={})[c.target.path]={t:acc(s.input),v:acc(s.output)};}
  let length=0;for(const n in ch)for(const p in ch[n])length=Math.max(length,ch[n][p].t.at(-1));
  return {j,names,parent,rest,bind,ch,length,idx:n=>{const i=names.indexOf(n);if(i<0)throw new Error(n);return i;}};
}
function sampleCh(c,time,isRot){const t=c.t;if(time<=t[0])return c.v[0];if(time>=t.at(-1))return c.v.at(-1);let k=0;while(t[k+1]<time)k++;const f=(time-t[k])/(t[k+1]-t[k]);return isRot?q.slerp(c.v[k],c.v[k+1],f):c.v[k].map((x,i)=>x+(c.v[k+1][i]-x)*f);}
export function locals(g,phase){
  const time=phase*g.length;return g.rest.map((r,i)=>{const c=g.ch[i];if(!c)return r;return{t:c.translation?sampleCh(c.translation,time,false):r.t,r:c.rotation?sampleCh(c.rotation,time,true):r.r,s:c.scale?sampleCh(c.scale,time,false):r.s};});
}
// world (rotation, position) relative to root node index `root` (excluded)
export function globals(g,loc,root){
  const out=[];const get=i=>{if(out[i])return out[i];if(i===root||g.parent[i]===-1&&i!==root){return out[i]={r:[0,0,0,1],p:[0,0,0],s:[1,1,1]};}
    const P=get(g.parent[i]);const L=loc[i];
    const p=v.add(P.p,q.rot(P.r,L.t.map((x,k)=>x*P.s[k])));return out[i]={r:q.norm(q.mul(P.r,L.r)),p,s:P.s.map((x,k)=>x*L.s[k])};};
  g.names.forEach((_,i)=>get(i));return out;
}
// bind world from IBM (column-major mat4)
export function bindOf(g,i){const m=g.bind[i];
  // invert affine: IBM = [R|t]; inv = [R^T | -R^T t]
  const R=[[m[0],m[4],m[8]],[m[1],m[5],m[9]],[m[2],m[6],m[10]]];const t=[m[12],m[13],m[14]];
  const sc=Math.hypot(R[0][0],R[1][0],R[2][0]);const Rn=R.map(r=>r.map(x=>x/sc));
  const RT=[[Rn[0][0],Rn[1][0],Rn[2][0]],[Rn[0][1],Rn[1][1],Rn[2][1]],[Rn[0][2],Rn[1][2],Rn[2][2]]];
  const p=RT.map(r=>-(r[0]*t[0]+r[1]*t[1]+r[2]*t[2])/sc);
  return {r:q.fromMat(RT),p,scale:1/sc};
}
