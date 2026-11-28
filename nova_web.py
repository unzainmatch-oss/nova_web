# PEGÁ SOLO ESTO ARRIBA DE TODO EL <script> QUE YA TENÉS, 
# reemplaza tu funcion openCine por esta:

function openCine(videoId, title){
  // Crea el overlay igual a tu foto si no existe
  if(!document.getElementById('cinemaOverlay')){
    const div = document.createElement('div');
    div.id='cinemaOverlay';
    div.innerHTML=`
    <style>
    #cinemaOverlay{position:fixed;top:0;left:0;right:0;bottom:0;background:black;z-index:9999;overflow-y:auto}
    .cine-top{height:80px;background:black;display:flex;align-items:center;justify-content:center}
    .bulb-btn{width:70px;height:70px;background:#111;border:3px solid yellow;border-radius:50%;display:flex;align-items:center;justify-content:center;font-size:36px;box-shadow:0 0 20px yellow}
    .cine-video-wrap{width:100%;aspect-ratio:16/9;background:black}
    .cine-video-wrap iframe{width:100%;height:100%;border:none}
    .cine-info{padding:14px;background:#050008}
    .cine-title{color:#00e5ff;font-weight:bold;font-size:18px;margin-bottom:12px}
    .cine-btn{width:200px;padding:10px;border-radius:20px;border:2px solid #00e5ff;font-weight:bold;margin-bottom:10px;display:block;text-align:center}
    .cine-btn-blue{background:#00a6ff;color:white;box-shadow:0 0 10px #00e5ff}
    .cine-btn-pink{background:#ff0a5c;color:white;box-shadow:0 0 10px #00e5ff}
    .cine-label{color:#00e5ff;margin-top:14px;margin-bottom:6px}
    .cine-quality{display:inline-block;padding:8px 14px;border-radius:20px;border:2px solid #00e5ff;color:#00e5ff;background:black;margin:4px;font-weight:bold;box-shadow:0 0 8px #00e5ff}
    </style>
    <div class="cine-top"><div class="bulb-btn" onclick="closeCine()">💡</div></div>
    <div class="cine-video-wrap" id="cinePlayer"></div>
    <div class="cine-info">
      <div class="cine-title" id="cineTitle"></div>
      <div class="cine-btn cine-btn-blue">🎬 CINE</div>
      <div class="cine-btn cine-btn-pink" onclick="document.getElementById('cinemaOverlay').requestFullscreen()">⛶ LLENO</div>
      <div class="cine-label">CALIDADES EXISTENTES:</div><div class="cine-quality">ORIGINAL</div>
      <div class="cine-label" style="color:#ffb000">CREAR NUEVA CALIDAD:</div>
      <div><span class="cine-quality">144p</span><span class="cine-quality">240p</span><span class="cine-quality">360p</span><span class="cine-quality">480p</span><span class="cine-quality">720p</span><span class="cine-quality">1080p</span></div>
    </div>`;
    document.body.appendChild(div);
  }
  document.getElementById('cineTitle').innerText=title||'pete vs vengadores';
  document.getElementById('cinePlayer').innerHTML='<iframe src="https://www.youtube-nocookie.com/embed/'+videoId+'?autoplay=1" allowfullscreen></iframe>';
  document.getElementById('cinemaOverlay').style.display='block';
}
function closeCine(){ document.getElementById('cinemaOverlay').style.display='none'; document.getElementById('cinePlayer').innerHTML=''; }