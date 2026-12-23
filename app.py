import io
import base64
import json
import streamlit.components.v1 as components
import numpy as np
import pandas as pd
import streamlit as st
import trimesh

st.set_page_config(page_title='3D Light Studio V4.0', layout='wide')
st.title('3D Light Studio V4.0')
st.caption('تصميم عبيد الحربي | شاشة LED افتراضية')
SIDE = 10.0
LIMIT = 1500000

@st.cache_data(show_spinner=False)
def make_points(raw, ext, shape, size, angles, offset, PITCH):
    N = int(SIDE / PITCH + 1e-9) + 1
    if raw:
        mesh = trimesh.load(io.BytesIO(raw), file_type=ext, force='mesh')
    elif shape == 'كرة':
        mesh = trimesh.creation.icosphere(subdivisions=4)
    elif shape == 'مكعب':
        mesh = trimesh.creation.box()
    else:
        mesh = trimesh.creation.cylinder(radius=0.5, height=1, sections=96)
    if mesh.is_empty or not np.isfinite(mesh.vertices).all():
        raise ValueError('المجسم فارغ أو غير صالح')
    mesh.apply_translation(-mesh.bounds.mean(axis=0))
    extent = float(max(mesh.extents))
    if extent <= 0:
        raise ValueError('أبعاد المجسم غير صالحة')
    mesh.apply_scale(size / extent)
    mesh.apply_transform(trimesh.transformations.euler_matrix(*np.radians(angles)))
    mesh.apply_translation(np.array(offset) + SIDE / 2)
    if np.any(mesh.bounds[0] < 0) or np.any(mesh.bounds[1] > (N-1)*PITCH):
        raise ValueError('المجسم خارج شبكة المسرح. قلل الحجم أو الإزاحة.')
    if mesh.area / PITCH**2 > 1000000:
        raise ValueError("التباعد صغير بالنسبة لمساحة المجسم؛ زد المسافة أو قلل الحجم.")
    # Subdivide the surface and snap vertices to the fixed LED lattice.
    # No interior filling and no allocation of the entire volume.
    vertices, faces = trimesh.remesh.subdivide_to_size(mesh.vertices, mesh.faces, max_edge=PITCH/2, max_iter=20)
    ijk = np.unique(np.rint(vertices / PITCH).astype(np.int32), axis=0)
    ijk = ijk[((ijk >= 0) & (ijk < N)).all(axis=1)]
    return ijk, mesh.vertices[mesh.faces].reshape(-1,3).astype(np.float32), np.repeat(mesh.face_normals,3,axis=0).astype(np.float32)

with st.sidebar:
    st.header('إعدادات المجسم')
    upload = st.file_uploader('رفع STL أو OBJ', type=['stl','obj'])
    shape = st.selectbox('مجسم تجريبي', ['كرة','مكعب','أسطوانة'])
    size = st.slider('أكبر بعد للمجسم (متر)', 0.3, 9.0, 3.0, 0.1)
    pitch_cm = st.number_input("المسافة بين الإضاءات (سم)", min_value=0.5, max_value=100.0, value=3.0, step=0.5)
    palette = st.selectbox('لون الإضاءة الجاهز', ['ذهبي','سماوي','أبيض','أخضر','أحمر','لون مخصص'], index=1)
    colors = {'ذهبي':'#FFD700','سماوي':'#00D9FF','أبيض':'#FFFFFF','أخضر':'#22FF77','أحمر':'#FF3434'}
    color = st.color_picker('لون الإضاءة المخصص', '#FFD700') if palette == 'لون مخصص' else colors[palette]
    brightness = st.slider('شدة الإضاءة %', 0, 100, 90)
    dot = st.slider('حجم النقطة على الشاشة (بكسل)', 1, 8, 2)
    angles = tuple(st.slider('دوران '+a, -180,180,0,5) for a in 'XYZ')
    offset = tuple(st.slider('إزاحة '+a+' (متر)', -4.0,4.0,0.0,0.1) for a in 'XYZ')
    frame = st.checkbox('إظهار حدود المسرح', False)
    axes = st.checkbox('إظهار المحاور', False)
    show = st.checkbox('تشغيل الإضاءات', True)
    st.header('مكتبة الخامات والأكسسوارات')
    textures = st.file_uploader('إضافة صور خامات', type=['png','jpg','jpeg','webp'], accept_multiple_files=True)
    accessories = st.file_uploader('مكتبة أكسسوارات STL / OBJ', type=['stl','obj'], accept_multiple_files=True)
    accessory_name = st.selectbox('اختيار أكسسوار', ['بدون','مكعب','كرة','أسطوانة'] + [f.name for f in accessories])
    accessory_size = st.slider('حجم الأكسسوار (متر)', .1, 3., .5)
    accessory_x = st.slider('موضع الأكسسوار X', 0.,10.,7.)
    accessory_y = st.slider('موضع الأكسسوار Y', 0.,10.,5.)
    accessory_z = st.slider('موضع الأكسسوار Z', 0.,10.,1.)
    run = st.button('تحديث المجسم', type='primary')

# Cache the geometry independently of color and display settings.
try:
    if run or 'surface' not in st.session_state or 'points' not in st.session_state or st.session_state.get('pitch_cm') != pitch_cm:
        with st.spinner('حساب نقاط السطح الخارجي...'):
            st.session_state.points, st.session_state.surface, st.session_state.normals = make_points(upload.getvalue() if upload else None, upload.name.rsplit('.',1)[-1].lower() if upload else '', shape, size, angles, offset, pitch_cm / 100)
            st.session_state.pitch_cm = pitch_cm
    ijk = st.session_state.points
    PITCH = st.session_state.pitch_cm / 100
    N = int(SIDE / PITCH + 1e-9) + 1
except Exception as e:
    st.error(str(e))
    st.stop()

st.info('بعد تغيير الملف أو الحجم أو الدوران أو الإزاحة اضغط تحديث المجسم. اللون والشدة يتغيران مباشرة.')
a,b,c = st.columns(3)
a.metric('إضاءات المسرح الافتراضية', f'{N**3:,}')
b.metric('الإضاءات العاملة', f'{len(ijk) if show and brightness else 0:,}')
c.metric('التباعد', f'{PITCH*100:g} cm')
# Send a single point buffer to the browser; no Python timer or rerun.
step = max(1, int(np.ceil(len(ijk)/150000)))
p = np.ascontiguousarray(ijk[::step] * PITCH, dtype='<f4')
center = ((ijk.min(axis=0)+ijk.max(axis=0))*PITCH/2).tolist()
cfg = dict(data=base64.b64encode(p.tobytes()).decode('ascii'), center=center,
           color=[int(color[i:i+2],16)/255*brightness/100 for i in (1,3,5)],
           pitch=PITCH, dot=dot, frame=frame, axes=axes, show=bool(show and brightness))
def packed(a):
    return base64.b64encode(np.ascontiguousarray(a,dtype='<f4').tobytes()).decode('ascii')
cfg['surface']=packed(st.session_state.surface)
cfg['normals']=packed(st.session_state.normals)
cfg['textures']=[dict(name=f.name, url='data:'+f.type+';base64,'+base64.b64encode(f.getvalue()).decode('ascii')) for f in textures]
if accessory_name != 'بدون':
    try:
        if accessory_name == 'مكعب': am=trimesh.creation.box()
        elif accessory_name == 'كرة': am=trimesh.creation.icosphere(subdivisions=3)
        elif accessory_name == 'أسطوانة': am=trimesh.creation.cylinder(radius=.5,height=1)
        else:
            f=next(f for f in accessories if f.name==accessory_name)
            am=trimesh.load(io.BytesIO(f.getvalue()),file_type=f.name.rsplit('.',1)[-1].lower(),force='mesh')
        am.apply_translation(-am.bounds.mean(axis=0)); am.apply_scale(accessory_size/max(am.extents)); am.apply_translation([accessory_x,accessory_y,accessory_z])
        cfg['accessory']=packed(am.vertices[am.faces].reshape(-1,3)); cfg['accessoryNormals']=packed(np.repeat(am.face_normals,3,axis=0))
    except Exception as e: st.warning(str(e))
html = """<!doctype html><html><head><meta charset="utf-8"><style>\n*{box-sizing:border-box}body{margin:0;background:#000;color:#eee;font:14px Arial}#bar{display:flex;flex-wrap:wrap;align-items:center;justify-content:center;gap:12px;padding:12px;background:#141414}button,select{background:#262626;color:white;border:1px solid #555;border-radius:7px;padding:9px}button{cursor:pointer}canvas{width:100%;height: 540px;display:block;touch-action:none}#msg{text-align:center;color:#aaa;padding:5px}label{display:flex;align-items:center;gap:6px}</style></head><body>\n<div id="bar" dir="rtl"><label>العرض <select id="mode"><option value="led">إضاءات</option><option value="surface">سطح</option></select></label><label>الخامة <select id="material"><option value="plain">لون سادة</option><option value="oak">سنديان</option><option value="walnut">جوز</option><option value="dark">خشب داكن</option></select></label><label><input id="floor" type="checkbox"> أرضية</label><label>خامة الأرضية <select id="floorMat"><option value="plain">رمادي</option><option value="oak">سنديان</option><option value="walnut">جوز</option></select></label><label><input id="strip" type="checkbox"> إضاءة خطية</label><input id="stripColor" type="color" value="#ffd700"><label><input id="acc" type="checkbox" checked> أكسسوار</label><button id="plusZoom">+</button><button id="minusZoom">−</button><button type="button" id="play">▶ تشغيل الدوران</button><label>المحور <select id="axis"><option>Z</option><option>X</option><option>Y</option></select></label><label>السرعة <input id="speed" type="range" min="5" max="90" value="15"><span id="val">15°/s</span></label><label>الجودة <select id="quality"><option value="12000">خفيف</option><option value="40000">متوسط</option><option value="150000">عالٍ</option></select></label><label><input type="checkbox" id="mark" checked> Obid</label><label>حجم الاسم <input id="marksize" type="range" min="15" max="85" value="65"></label><label>لون الاسم <input id="ink" type="color" value="#ffd700"></label><button id="goldink">اسم ذهبي</button><button id="goldlight">ذهبي للمعاينة</button><label>حجم الزجاجة <input id="glasssize" type="range" min="2" max="40" value="8"></label><button id="export">تنزيل العرض النهائي HTML</button><label>مدة الفيديو <select id="duration"><option>10</option><option>15</option><option>24</option><option>30</option></select></label><label>الدقة <select id="resolution"><option value="720">720p</option><option value="1080" selected>1080p</option><option value="2160">4K</option></select></label><button id="video">تنزيل فيديو</button><button id="png">تنزيل PNG</button><button id="gif">تنزيل GIF</button><span id="status"></span><span id="fps">FPS: —</span><button type="button" id="reset">إعادة الزاوية</button></div><canvas id="c"></canvas><div id="msg">اسحب لتغيير زاوية المشاهدة • إصبعان أو عجلة الفأرة للتقريب</div>\n<script>\nconst cfg=__CFG__; const presentation=cfg.presentation || null; const canvas=document.getElementById(\'c\'); const gl=canvas.getContext(\'webgl\',{antialias:false,alpha:false,preserveDrawingBuffer:true,powerPreference:\'high-performance\'});\nif(!gl){document.getElementById(\'msg\').textContent=\'WebGL غير متاح في هذا المتصفح\';}else{try{\nconst vs=`attribute vec3 p; attribute vec3 normal; varying vec3 pos,nrm; uniform vec3 center, axis; uniform float angle,yaw,pitch,zoom,aspect,dot,spin; void main(){pos=p; nrm=normal; vec3 q=p; if(spin>0.5){q-=center; q=q*cos(angle)+cross(axis,q)*sin(angle)+axis*dotProduct(axis,q)*(1.0-cos(angle)); q+=center; nrm=nrm*cos(angle)+cross(axis,nrm)*sin(angle)+axis*dot(axis,nrm)*(1.0-cos(angle));} q-=vec3(5.0); float x=q.x*cos(yaw)-q.y*sin(yaw); float y=q.x*sin(yaw)+q.y*cos(yaw); float z=q.z*cos(pitch)-y*sin(pitch); float depth=y*cos(pitch)+q.z*sin(pitch); gl_Position=vec4(x*zoom/aspect,z*zoom,depth/20.0,1.0); gl_PointSize=dot;}`.replace(\'dotProduct(axis,q)\',\'dot(axis,q)\').replace(\'aspect,dot,spin\',\'aspect,pointSize,spin\').replace(\'gl_PointSize=dot\',\'gl_PointSize=pointSize\');\nconst fs=`precision mediump float; uniform vec3 color; uniform float points, marked, textScale; uniform sampler2D stamp, woodTex; uniform float mat; varying vec3 pos,nrm; void main(){if(points<0.5){vec3 c=color; if(mat>0.5){vec3 n=normalize(nrm); vec2 uv=abs(n.z)>.6?pos.xy:(abs(n.x)>.6?pos.yz:pos.xz); float grain=.5+.5*sin(uv.x*120.0+3.0*sin(uv.y*9.0)+sin(uv.x*37.0)); if(mat<3.5){vec3 base=mat<1.5?vec3(.66,.43,.22):mat<2.5?vec3(.32,.16,.075):vec3(.16,.085,.045);c=base*(.72+.45*grain);}else{c=texture2D(woodTex,fract(uv*.5)).rgb;} } if(length(nrm)>.1)c*=.45+.55*abs(dot(normalize(nrm),normalize(vec3(.4,-.6,.8)))); gl_FragColor=vec4(c,1.0);return;} vec2 uv=gl_PointCoord; float r=distance(uv,vec2(.5)); if(r>.5)discard; if(marked<.5){gl_FragColor=vec4(color,1.0);return;} float rim=smoothstep(.36,.46,r)*(1.0-smoothstep(.47,.5,r)); float shine=exp(-150.0*dot(uv-vec2(.32,.25),uv-vec2(.32,.25))); vec3 glass=color*(.48+.45*rim)+vec3(shine*.12); vec2 t=(uv-.5)/vec2(textScale,textScale*.5)+.5; if(t.x>=0.0 && t.x<=1.0 && t.y>=0.0 && t.y<=1.0){vec4 ink=texture2D(stamp,t);glass=mix(glass,ink.rgb,ink.a);} gl_FragColor=vec4(glass,1.0);}`;\nfunction shader(type,src){const s=gl.createShader(type);gl.shaderSource(s,src);gl.compileShader(s);if(!gl.getShaderParameter(s,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(s));return s}const prog=gl.createProgram();gl.attachShader(prog,shader(gl.VERTEX_SHADER,vs));gl.attachShader(prog,shader(gl.FRAGMENT_SHADER,fs));gl.linkProgram(prog);if(!gl.getProgramParameter(prog,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(prog));gl.useProgram(prog);\nconst loc=gl.getAttribLocation(prog,\'p\');gl.enableVertexAttribArray(loc);const u={};for(const n of [\'center\',\'axis\',\'angle\',\'yaw\',\'pitch\',\'zoom\',\'aspect\',\'pointSize\',\'spin\',\'color\',\'points\',\'marked\',\'textScale\',\'stamp\',\'mat\',\'woodTex\'])u[n]=gl.getUniformLocation(prog,n);\nconst mark=document.getElementById(\'mark\'), marksize=document.getElementById(\'marksize\'), ink=document.getElementById(\'ink\'), glasssize=document.getElementById(\'glasssize\'); const stampCanvas=document.createElement(\'canvas\');stampCanvas.width=256;stampCanvas.height=128;const ctx=stampCanvas.getContext(\'2d\');const tex=gl.createTexture();gl.activeTexture(gl.TEXTURE0);gl.bindTexture(gl.TEXTURE_2D,tex);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.LINEAR);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE);function updateStamp(){ctx.clearRect(0,0,256,128);ctx.font=\'bold 96px Arial\';ctx.textAlign=\'center\';ctx.textBaseline=\'middle\';ctx.fillStyle=ink.value;ctx.fillText(\'Obid\',128,64,248);gl.bindTexture(gl.TEXTURE_2D,tex);gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,stampCanvas);}updateStamp();gl.uniform1i(u.stamp,0);ink.oninput=()=>{updateStamp();invalidate()};document.getElementById("goldink").onclick=()=>{ink.value="#ffd700";updateStamp();invalidate()};document.getElementById("goldlight").onclick=()=>{const b=Math.max(...cfg.color);cfg.color=[b,b*0.843,0];invalidate()};mark.onchange=marksize.oninput=glasssize.oninput=()=>invalidate();\nconst raw=atob(cfg.data), bytes=new Uint8Array(raw.length);for(let i=0;i<raw.length;i++)bytes[i]=raw.charCodeAt(i);const data=new Float32Array(bytes.buffer);function buffer(a){const b=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,b);gl.bufferData(gl.ARRAY_BUFFER,a,gl.STATIC_DRAW);return b}const pb=buffer(data);const total=data.length/3;const qualityBuffers=new Map();function qualityBuffer(limit){if(qualityBuffers.has(limit))return qualityBuffers.get(limit);const count=Math.min(total,limit), a=new Float32Array(count*3);for(let i=0;i<count;i++){const j=Math.floor(i*total/count)*3;a.set(data.subarray(j,j+3),i*3)}const result=[buffer(a),count];qualityBuffers.set(limit,result);return result}let selected=qualityBuffer(12000);const lines=[];for(const a of [0,10])for(const b of [0,10])lines.push(0,a,b,10,a,b,a,0,b,a,10,b,a,b,0,a,b,10);const fb=buffer(new Float32Array(lines));const ab=buffer(new Float32Array([0,0,0,10,0,0,0,0,0,0,10,0,0,0,0,0,0,10]));\nconst el=id=>document.getElementById(id); const normalLoc=gl.getAttribLocation(prog,'normal');
function decode(s){return new Float32Array(Uint8Array.from(atob(s),c=>c.charCodeAt(0)).buffer)}
function meshBuffer(p,n){const a=decode(p);return [buffer(a),a.length/3,buffer(decode(n))]}
const surface=meshBuffer(cfg.surface,cfg.normals), accessory=cfg.accessory?meshBuffer(cfg.accessory,cfg.accessoryNormals):null;
const floorMesh=[buffer(new Float32Array([0,0,0,10,0,0,10,10,0,0,0,0,10,10,0,0,10,0])),6,buffer(new Float32Array(Array.from({length:6},()=>[0,0,1]).flat()))];
const stripMesh=buffer(new Float32Array([0,0,.015,10,0,.015,10,0,.015,10,10,.015,10,10,.015,0,10,.015,0,10,.015,0,0,.015]));
const images=[];for(const t of cfg.textures||[]){const i=images.length;for(const id of ['material','floorMat']){const o=document.createElement('option');o.value='tex'+i;o.textContent=t.name;el(id).appendChild(o)}const texture=gl.createTexture();gl.activeTexture(gl.TEXTURE1);gl.bindTexture(gl.TEXTURE_2D,texture);gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,1,1,0,gl.RGBA,gl.UNSIGNED_BYTE,new Uint8Array([150,100,60,255]));gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE);images.push(texture);const im=new Image();im.onload=()=>{gl.activeTexture(gl.TEXTURE1);gl.bindTexture(gl.TEXTURE_2D,texture);gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,im);gl.activeTexture(gl.TEXTURE0);invalidate()};im.src=t.url;}gl.activeTexture(gl.TEXTURE0);gl.uniform1i(u.woodTex,1);
const extraIds=['mode','material','floor','floorMat','strip','stripColor','acc'];for(const id of extraIds){el(id).oninput=()=>invalidate();if(presentation?.extras && id in presentation.extras){if(el(id).type==='checkbox')el(id).checked=presentation.extras[id];else el(id).value=presentation.extras[id]}}
function extras(){return Object.fromEntries(extraIds.map(id=>[id,el(id).type==='checkbox'?el(id).checked:el(id).value]))}
function meshDraw(m,col,spin,material){gl.enableVertexAttribArray(normalLoc);gl.bindBuffer(gl.ARRAY_BUFFER,m[2]);gl.vertexAttribPointer(normalLoc,3,gl.FLOAT,false,0,0);let v=({plain:0,oak:1,walnut:2,dark:3})[material]??4;if(v===4){gl.activeTexture(gl.TEXTURE1);gl.bindTexture(gl.TEXTURE_2D,images[+material.slice(3)]);gl.activeTexture(gl.TEXTURE0)}gl.uniform1f(u.mat,v);draw(m[0],m[1],gl.TRIANGLES,col,spin);gl.uniform1f(u.mat,0);gl.disableVertexAttribArray(normalLoc);gl.vertexAttrib3f(normalLoc,0,0,0)}
let running=false,angle=0,yaw=.65,pitch=.45,zoom=.15,last=0,axis=[0,0,1],speed=15;const play=document.getElementById(\'play\');play.onclick=()=>{running=!running;play.textContent=running?\'⏸ إيقاف الدوران\':\'▶ تشغيل الدوران\';last=0;invalidate()};document.getElementById(\'axis\').onchange=e=>{axis=({X:[1,0,0],Y:[0,1,0],Z:[0,0,1]})[e.target.value];angle=0;invalidate()};document.getElementById(\'speed\').oninput=e=>{speed=+e.target.value;document.getElementById(\'val\').textContent=speed+\'°/s\';};document.getElementById(\'reset\').onclick=()=>{angle=0;invalidate()};document.getElementById(\'quality\').onchange=e=>{selected=qualityBuffer(+e.target.value);invalidate()};if(presentation){running=presentation.running;angle=presentation.angle;yaw=presentation.yaw;pitch=presentation.pitch;zoom=presentation.zoom;axis=presentation.axis;speed=presentation.speed;mark.checked=presentation.mark;marksize.value=presentation.marksize;ink.value=presentation.ink;glasssize.value=presentation.glasssize;selected=qualityBuffer(presentation.quality);updateStamp();document.getElementById('bar').style.display='none';document.getElementById('msg').style.display='none';canvas.style.height='100vh';}document.getElementById('export').onclick=()=>{const state={extras:extras(),running,angle,yaw,pitch,zoom,axis,speed,mark:mark.checked,marksize:marksize.value,ink:ink.value,glasssize:glasssize.value,quality:+document.getElementById('quality').value};const copy={...cfg,frame:false,axes:false,presentation:state};const doc=document.documentElement.cloneNode(true);const script=doc.querySelector('script');script.textContent=script.textContent.replace(/const cfg=.*?; const presentation=/s,()=> 'const cfg='+JSON.stringify(copy)+'; const presentation=');doc.querySelector('#bar').style.display='none';doc.querySelector('#msg').style.display='none';doc.querySelector('canvas').style.height='100vh';const blob=new Blob(['<!doctype html>'+doc.outerHTML],{type:'text/html;charset=utf-8'});const url=URL.createObjectURL(blob);const a=document.createElement('a');a.href=url;a.download='Obid-Show.html';document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),30000);};const fingers=new Map();let pinch=0;function distance(){const a=[...fingers.values()];return a.length===2?Math.hypot(a[0][0]-a[1][0],a[0][1]-a[1][1]):0}canvas.onpointerdown=e=>{if(presentation)return;fingers.set(e.pointerId,[e.clientX,e.clientY]);canvas.setPointerCapture(e.pointerId);pinch=distance()};canvas.onpointermove=e=>{if(!fingers.has(e.pointerId))return;const old=fingers.get(e.pointerId);fingers.set(e.pointerId,[e.clientX,e.clientY]);if(fingers.size===2){const d=distance();if(pinch>0)zoom=Math.max(.03,Math.min(2,zoom*d/pinch));pinch=d}else if(fingers.size===1){yaw+=(e.clientX-old[0])*.008;pitch=Math.max(-1.55,Math.min(1.55,pitch+(e.clientY-old[1])*.008))}invalidate()};canvas.onpointerup=canvas.onpointercancel=e=>{fingers.delete(e.pointerId);pinch=distance()};el('plusZoom').onclick=()=>{zoom=Math.min(2,zoom*1.2);invalidate()};el('minusZoom').onclick=()=>{zoom=Math.max(.03,zoom/1.2);invalidate()};canvas.addEventListener(\'wheel\',e=>{e.preventDefault();if(presentation)return;zoom=Math.max(.03,Math.min(2,zoom*Math.exp(-e.deltaY*.001)));invalidate()},{passive:false});\nfunction draw(buf,count,mode,col,spin){gl.bindBuffer(gl.ARRAY_BUFFER,buf);gl.vertexAttribPointer(loc,3,gl.FLOAT,false,0,0);gl.uniform3fv(u.color,col);gl.uniform1f(u.spin,spin);gl.uniform1f(u.points,mode===gl.POINTS?1:0);gl.drawArrays(mode,0,count)}\nlet exportSize=null, exporting=false; let pending=false,frames=0,fpsStart=0;function invalidate(){if(exporting)return;if(!pending){pending=true;requestAnimationFrame(render)}}function render(t){pending=false;if(running&&last)angle=(angle+Math.min((t-last)/1000,.25)*speed*Math.PI/180)%(2*Math.PI);last=t;const dpr=1,w=exportSize?exportSize[0]:Math.max(1,Math.round(canvas.clientWidth*dpr)),h=exportSize?exportSize[1]:Math.max(1,Math.round(canvas.clientHeight*dpr));if(canvas.width!==w||canvas.height!==h){canvas.width=w;canvas.height=h}gl.viewport(0,0,w,h);gl.clearColor(0,0,0,1);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);gl.enable(gl.DEPTH_TEST);gl.uniform3fv(u.center,cfg.center);gl.uniform3fv(u.axis,axis);for(const [k,v] of Object.entries({angle,yaw,pitch,zoom:zoom*Math.min(1,w/h),aspect:w/h,pointSize:(mark.checked?Math.min(+glasssize.value,Math.max(1,0.8*cfg.pitch*zoom*Math.min(w,h)/2),gl.getParameter(gl.ALIASED_POINT_SIZE_RANGE)[1]):cfg.dot)*dpr}))gl.uniform1f(u[k],v);gl.uniform1f(u.marked,mark.checked?1:0);gl.uniform1f(u.textScale,+marksize.value/100);if(cfg.frame)draw(fb,lines.length/3,gl.LINES,[.3,.3,.3],0);if(cfg.axes)draw(ab,6,gl.LINES,[.6,.6,.6],0);if(el('floor').checked)meshDraw(floorMesh,[.32,.32,.32],0,el('floorMat').value);if(el('strip').checked){const c=el('stripColor').value;draw(stripMesh,8,gl.LINES,[1,3,5].map(i=>parseInt(c.slice(i,i+2),16)/255),0)}if(accessory&&el('acc').checked)meshDraw(accessory,[.65,.65,.65],0,'plain');if(el('mode').value==='surface')meshDraw(surface,cfg.color,1,el('material').value);else if(cfg.show)draw(selected[0],selected[1],gl.POINTS,cfg.color,1);if(running){if(!fpsStart)fpsStart=t;frames++;if(t-fpsStart>=1000){document.getElementById(\'fps\').textContent=\'FPS: \'+Math.round(frames*1000/(t-fpsStart));frames=0;fpsStart=t}invalidate()}else{fpsStart=0;frames=0;last=0;document.getElementById(\'fps\').textContent=\'FPS: —\'}}if(presentation){canvas.ondblclick=()=>{if(document.fullscreenElement)document.exitFullscreen();else document.documentElement.requestFullscreen?.();};}
const status=document.getElementById('status');
function saveBlob(blob,name){const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download=name;document.body.appendChild(a);a.click();setTimeout(()=>{URL.revokeObjectURL(a.href);a.remove()},30000)}
function setupExport(h){if(exporting)return null;exporting=true;const old={running,angle,frame:cfg.frame,axes:cfg.axes};running=false;cfg.frame=false;cfg.axes=false;exportSize=[Math.round(h*16/9/2)*2,h];return old}
function finishExport(old){exportSize=null;running=old.running;angle=old.angle;cfg.frame=old.frame;cfg.axes=old.axes;last=0;exporting=false;invalidate()}
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
document.getElementById('png').onclick=()=>{const old=setupExport(+document.getElementById('resolution').value);if(!old)return;try{render(performance.now());canvas.toBlob(b=>{if(b)saveBlob(b,'Obid.png')},'image/png')}finally{finishExport(old)}};
document.getElementById('video').onclick=async()=>{if(exporting)return;if(!window.MediaRecorder||!canvas.captureStream){status.textContent='المتصفح لا يدعم تسجيل الفيديو';return}const mime=['video/mp4;codecs=avc1.420034','video/mp4','video/webm;codecs=vp9','video/webm'].find(x=>MediaRecorder.isTypeSupported(x));if(!mime){status.textContent='لا توجد صيغة تسجيل مدعومة';return}const old=setupExport(+document.getElementById('resolution').value);let stream,rec;try{render(performance.now());stream=canvas.captureStream(30);rec=new MediaRecorder(stream,{mimeType:mime,videoBitsPerSecond:12000000});const chunks=[];rec.ondataavailable=e=>{if(e.data.size)chunks.push(e.data)};const done=new Promise((resolve,reject)=>{rec.onstop=resolve;rec.onerror=reject});rec.start();const seconds=+document.getElementById('duration').value,start=performance.now();while(performance.now()-start<seconds*1000){const elapsed=(performance.now()-start)/1000;angle=old.angle+elapsed*speed*Math.PI/180;render(performance.now());status.textContent='تسجيل '+Math.floor(elapsed)+' / '+seconds;await sleep(33)}rec.stop();await done;const mp4=rec.mimeType.includes('mp4');saveBlob(new Blob(chunks,{type:rec.mimeType}),mp4?'Obid.mp4':'Obid.webm');status.textContent=mp4?'تم تنزيل MP4':'تم تنزيل WebM؛ يحتاج تحويل إلى MP4 للواتساب'}catch(e){status.textContent=e.message}finally{if(rec&&rec.state!=='inactive')rec.stop();if(stream)stream.getTracks().forEach(t=>t.stop());finishExport(old)}};
// GIF89a, fixed RGB332 palette, literal codes with periodic dictionary resets.
document.getElementById('gif').onclick=async()=>{const old=setupExport(360);if(!old)return;try{const [w,h]=exportSize, out=[], put=(...v)=>out.push(...v), word=n=>put(n&255,n>>8), str=s=>put(...Array.from(s,c=>c.charCodeAt(0)));str('GIF89a');word(w);word(h);put(247,0,0);for(let i=0;i<256;i++)put(Math.round((i>>5)*255/7),Math.round(((i>>2)&7)*255/7),(i&3)*85);put(33,255,11);str('NETSCAPE2.0');put(3,1,0,0,0);const c=document.createElement('canvas');c.width=w;c.height=h;const ctx=c.getContext('2d',{willReadFrequently:true});const frames=Math.min(60,+document.getElementById('duration').value*10);for(let f=0;f<frames;f++){angle=old.angle+f/10*speed*Math.PI/180;render(performance.now());ctx.drawImage(canvas,0,0);const pixels=ctx.getImageData(0,0,w,h).data;put(33,249,4,4,10,0,0,0,44);word(0);word(0);word(w);word(h);put(0,8);let bits=0,n=0,block=[];function byte(b){block.push(b);if(block.length===255){put(255,...block);block=[]}}function code(v){bits|=v<<n;n+=9;while(n>=8){byte(bits&255);bits>>>=8;n-=8}}for(let i=0;i<w*h;i++){if(i%200===0)code(256);const j=i*4;code((pixels[j]&224)|((pixels[j+1]&224)>>3)|(pixels[j+2]>>6))}code(257);if(n)byte(bits&255);if(block.length)put(block.length,...block);put(0);status.textContent='GIF '+(f+1)+' / '+frames;await sleep(0)}put(59);saveBlob(new Blob([new Uint8Array(out)],{type:'image/gif'}),'Obid.gif');status.textContent='تم تنزيل GIF'}catch(e){status.textContent=e.message}finally{finishExport(old)}};
new ResizeObserver(invalidate).observe(canvas);invalidate();\n}catch(e){document.getElementById(\'msg\').textContent=e.message;}}\n</script></body></html>"""
components.html(html.replace('__CFG__', json.dumps(cfg).replace('<', '\\u003c')), height=1050, scrolling=False)
if step > 1:
    st.caption('تم تخفيف نقاط المعاينة فقط لتحسين الأداء؛ التصدير يحتفظ بجميع النقاط.')
st.caption("اضبط العرض ثم اضغط تنزيل العرض النهائي HTML داخل نافذة العرض. افتح الملف محلياً؛ انقر مرتين لملء الشاشة إن كان المتصفح يدعم ذلك.")
st.caption('الدوران بصري مستمر دون إعادة مطابقة الشبكة أثناء الحركة. التصدير يحفظ المجسم الأساسي قبل الدوران.')
if st.button('تجهيز ملف الإحداثيات CSV'):
    df = pd.DataFrame(ijk,columns=['ix','iy','iz'])
    for a in 'xyz':
        df[a+'_m'] = df['i'+a]*PITCH
    df['led_id'] = (df.ix.astype('int64')*N+df.iy)*N+df.iz
    df['color'] = color
    df['brightness_percent'] = brightness if show else 0
    st.download_button('تحميل CSV',df.to_csv(index=False).encode(),'led_points.csv','text/csv')
st.caption('حجم الزجاج مقيد بالتباعد الظاهر لتقليل التداخل؛ كبّر العرض لقراءة الاسم. محاكاة رقمية فقط؛ لا تحتاج إلى LED حقيقية. تقريب السطح إلى أقرب نقاط الشبكة، وليس محاكاة فيزيائية للضوء.')
