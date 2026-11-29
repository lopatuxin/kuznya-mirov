// Ноги клипа «Ходьба»: мах бедра выше TH_LIM° и сгиб колена выше KN_LIM° сжимаются (TH_K, KN_K) — у клипа
// колено в махе доходило до 90°, бедро до 47° (шаг «вприпрыжку», колено протыкало подол). Опора не трогается.
import {loadGlb,locals,globals,q,v} from './glb.mjs';
const D2R=Math.PI/180,R2D=180/Math.PI;
export function legCorrections(g,P={}){
  const root=g.idx('Armature');const id=n=>g.idx('mixamorig:'+n);
  const TH_LIM=P.thLim??30,TH_K=P.thK??0.4,KN_LIM=P.knLim??40,KN_K=P.knK??0.45,KEYS=P.legKeys??24;
  const ANKLE_X=P.ankleX??0.11,TOE_IN=P.toeIn??8,FOOT_PITCH=P.footPitch??-40,TOE_GROUND=P.toeGround??0.06,TOE_BLEND=P.toeBlend??0.025;
  const out={},report={};
  for(const s of ['Left','Right']){
    const up=id(s+'UpLeg'),kn=id(s+'Leg'),ft=id(s+'Foot'),tb=id(s+'ToeBase');
    const kUp=[],kKn=[],kFt=[];const prev={};
    const eul=(n,qq)=>{let e=q.toEuler(qq);const p=prev[n];if(p)e=e.map((x,i)=>{while(x-p[i]>180)x-=360;while(x-p[i]<-180)x+=360;return x;});prev[n]=e;return e.map(x=>+x.toFixed(2));};
    const rows=[];
    // ноги модели расходятся от бёдер наружу (щиколотки на ±0.165 м при бёдрах на ±0.09): бедро приводится к середине
    const Bg=globals(g,g.rest,root);const side=Bg[up].p[0]>0?1:-1;
    const adduct=Math.atan2(Math.abs(Bg[ft].p[0])-ANKLE_X,Bg[up].p[1]-Bg[ft].p[1]);
    let Rz=q.axis([0,0,1],adduct);if(q.rot(Rz,[0,-1,0])[0]*side>0)Rz=q.inv(Rz);
    for(let k=0;k<KEYS;k++){const ph=k/KEYS;const G=globals(g,locals(g,ph),root);
      const th=v.sub(G[kn].p,G[up].p),sh=v.sub(G[ft].p,G[kn].p);
      const thigh=Math.atan2(th[2],-th[1])*R2D;const knee=Math.acos(v.dot(v.norm(th),v.norm(sh)))*R2D;
      const thT=thigh<=TH_LIM?thigh:TH_LIM+(thigh-TH_LIM)*TH_K;const knT=knee<=KN_LIM?knee:KN_LIM+(knee-KN_LIM)*KN_K;
      const Rt=q.mul(Rz,q.axis([1,0,0],-(thT-thigh)*D2R));
      kUp.push({at:+ph.toFixed(4),turn:eul('u',q.mul(q.inv(G[up].r),q.mul(Rt,G[up].r)))});
      const hinge=v.norm(q.rot(Rt,v.cross(th,sh)));const shN=q.rot(Rt,sh),thN=q.rot(Rt,th);
      let Rk=q.axis(hinge,(knee-knT)*D2R);const test=q.rot(Rk,shN);
      if(Math.acos(v.dot(v.norm(thN),v.norm(test)))*R2D>knee+1e-3) Rk=q.axis(hinge,-(knee-knT)*D2R);
      const Wsh=q.mul(Rt,G[kn].r);
      kKn.push({at:+ph.toFixed(4),turn:eul('k',q.mul(q.inv(Wsh),q.mul(Rk,Wsh)))});
      // стопа в воздухе: носок не ниже FOOT_PITCH° (клип вёл её носком вниз до −75°)
      const Rkt=q.mul(Rk,Rt);const toe=q.rot(Rkt,v.sub(G[tb].p,G[ft].p));
      const toeY=G[up].p[1]+thN[1]+q.rot(Rk,shN)[1]+toe[1];
      const pitch=Math.atan2(toe[1],Math.hypot(toe[0],toe[2]))*R2D;
      const air=Math.min(1,Math.max(0,(toeY-TOE_GROUND)/TOE_BLEND));
      const lift=pitch<FOOT_PITCH?air*(FOOT_PITCH-pitch):0;
      let Rf=q.axis([1,0,0],-lift*D2R);if(q.rot(Rf,toe)[1]<toe[1])Rf=q.axis([1,0,0],lift*D2R);
      // подошва не кренится от приведения бедра, носок доворачивается внутрь на TOE_IN°
      const toeH=q.rot(q.inv(Rz),toe);let Ry=q.axis([0,1,0],TOE_IN*D2R);if(q.rot(Ry,toeH)[0]*side>toeH[0]*side)Ry=q.inv(Ry);
      const Wft=q.mul(Rkt,G[ft].r);
      kFt.push({at:+ph.toFixed(4),turn:eul('f',q.mul(q.inv(Wft),q.mul(q.mul(Rf,q.mul(Ry,q.inv(Rz))),Wft)))});
      rows.push([+ph.toFixed(3),+thigh.toFixed(0),+thT.toFixed(0),+knee.toFixed(0),+knT.toFixed(0),+pitch.toFixed(0),+(pitch+lift).toFixed(0)]);
    }
    out[`mixamorig:${s}UpLeg`]=kUp;out[`mixamorig:${s}Leg`]=kKn;out[`mixamorig:${s}Foot`]=kFt;report[s]=rows;
  }
  return {out,report};
}
