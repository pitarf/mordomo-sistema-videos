"""Render determinístico: cenário + personagem rig consistente + legenda + câmera."""
import os, subprocess, json
from PIL import Image, ImageDraw, ImageFont
BASE=os.path.dirname(os.path.abspath(__file__)); W,H=720,1280; FPS=24
def font(s):
    try: return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",s)
    except: return ImageFont.load_default()
def personagem(d,x,y,expr,acao,t):
    # rig fixo: cabeça branca, boné listrado, jardineira azul, lenço vermelho, sombra
    d.ellipse([x-70,y+250,x+70,y+275],fill=(0,0,0,90))
    bob=int(6*__import__("math").sin(t*6))
    d.line([x,y+120,x-45,y+255],fill=(20,20,20),width=14); d.line([x,y+120,x+45,y+255],fill=(20,20,20),width=14)
    d.rounded_rectangle([x-55,y+40+bob,x+55,y+150+bob],18,fill=(35,90,180))  # jardineira
    d.rectangle([x-55,y+40+bob,x+55,y+75+bob],fill=(240,240,240))
    d.polygon([(x-18,y+55+bob),(x+18,y+55+bob),(x,y+95+bob)],fill=(220,40,40))  # lenço
    arm={"aponta":(x+110,y+30),"comemora":(x+100,y-40),"segura bilhete":(x+90,y+90)}.get(acao,(x+80,y+110))
    d.line([x+45,y+70+bob,arm[0],arm[1]+bob],fill=(20,20,20),width=12)
    d.line([x-45,y+70+bob,x-85,y+120+bob],fill=(20,20,20),width=12)
    d.ellipse([x-62,y-95+bob,x+62,y+45+bob],fill=(255,255,255),outline=(20,20,20),width=4)
    for i in range(5): d.rectangle([x-62+i*25,y-98+bob,x-40+i*25,y-62+bob],fill=(35,90,180) if i%2 else (255,255,255))
    d.rounded_rectangle([x-70,y-66+bob,x+85,y-48+bob],8,fill=(35,90,180))  # aba acima dos olhos
    ey=y-25+bob; d.ellipse([x-28,ey,x-14,ey+14],fill=(0,0,0)); d.ellipse([x+14,ey,x+28,ey+14],fill=(0,0,0))
    if expr in("feliz","surpreso"): d.arc([x-25,y-5+bob,x+25,y+35+bob],10,170,fill=(0,0,0),width=5)
    elif expr in("triste","medo","culpado"): d.arc([x-25,y+15+bob,x+25,y+50+bob],190,350,fill=(0,0,0),width=5)
    else: d.line([x-18,y+18+bob,x+18,y+18+bob],fill=(0,0,0),width=5)
def legenda(d,texto,t,dur):
    palavras=texto.split(); n=max(1,int(len(palavras)*min(1,t/dur))+1)
    trecho=" ".join(palavras[max(0,n-2):n]); f=font(64)
    bbox=d.textbbox((0,0),trecho,font=f); tw=bbox[2]-bbox[0]
    if tw>W-80: f=font(42); bbox=d.textbbox((0,0),trecho,font=f); tw=bbox[2]-bbox[0]
    x=(W-tw)//2; y=int(H*0.40)
    d.text((x,y),trecho,font=f,fill=(255,255,255),stroke_width=6,stroke_fill=(0,0,0))
def render(plan,outdir):
    os.makedirs(outdir,exist_ok=True); frames=os.path.join(outdir,"frames"); os.makedirs(frames,exist_ok=True)
    idx=0; qa=[]
    for cena in plan["cenas"]:
        bg=Image.open(os.path.join(BASE,"static",cena["cenario"])).convert("RGB")
        total=int(cena["duracao"]*FPS)
        for i in range(total):
            t=i/FPS; p=i/total; zoom=1.05+0.12*p
            cw,ch=int(bg.width/zoom),int(bg.height/zoom)
            ox=int((bg.width-cw)*(p if "direita" in cena["camera"] else 1-p)); oy=(bg.height-ch)//2
            img=bg.crop((ox,oy,ox+cw,oy+ch)).resize((W,H)).convert("RGBA")
            d=ImageDraw.Draw(img,"RGBA")
            x=int(W*0.5+(p-0.5)*60); personagem(d,x,int(H*0.58),cena["personagem"]["expressao"],cena["personagem"]["acao"],t)
            legenda(d,cena["fala"],t,cena["duracao"])
            img.convert("RGB").save(os.path.join(frames,f"{idx:04d}.jpg"),quality=88)
            if i in (0,total//2,total-1): qa.append(os.path.join(frames,f"{idx:04d}.jpg"))
            idx+=1
    mp4=os.path.join(outdir,"prova.mp4")
    subprocess.run(["ffmpeg","-y","-framerate",str(FPS),"-i",os.path.join(frames,"%04d.jpg"),
      "-c:v","libx264","-pix_fmt","yuv420p","-crf","20","-movflags","+faststart",mp4],check=True,capture_output=True)
    # folha QA
    thumbs=[Image.open(q).resize((180,320)) for q in qa]
    sheet=Image.new("RGB",(180*6,320*3),(20,20,20))
    for i,th in enumerate(thumbs): sheet.paste(th,((i%6)*180,(i//6)*320))
    sheet.save(os.path.join(outdir,"qa-sheet.jpg"),quality=90)
    return mp4,os.path.join(outdir,"qa-sheet.jpg")
