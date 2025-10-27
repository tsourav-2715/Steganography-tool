#!/usr/bin/env python3
"""
Flask Steganography Tool
- Accepts PNG/JPEG/JPG carriers
- Converts internally to 24-bit BMP
- Embeds/extracts using LSB (1/2/4 bits), optional AES-256
- Returns stego as PNG (lossless, compressed, stable size)
"""
from flask import Flask, render_template, request, jsonify, send_file
import io, base64, struct, binascii
from Crypto.Cipher import AES
from Crypto.Protocol.KDF import PBKDF2
from Crypto.Random import get_random_bytes
from Crypto.Hash import SHA256
from PIL import Image

app = Flask(__name__, template_folder="templates", static_folder="static")
app.config['MAX_CONTENT_LENGTH'] = 128 * 1024 * 1024

PBKDF2_ROUNDS = 200_000
MAGIC = b"ASG1"

# ---------------- Crypto ----------------
def derive_key(password: str, salt: bytes) -> bytes:
    return PBKDF2(password.encode('utf-8'), salt, dkLen=32, count=PBKDF2_ROUNDS, hmac_hash_module=SHA256)

def pkcs7_pad(b: bytes, block=16) -> bytes:
    n = block - (len(b) % block)
    return b + bytes([n]) * n

def pkcs7_unpad(b: bytes, block=16) -> bytes:
    n = b[-1]
    return b[:-n]

def aes_encrypt(pt: bytes, pwd: str):
    salt = get_random_bytes(16)
    key = derive_key(pwd, salt)
    iv = get_random_bytes(16)
    ct = AES.new(key, AES.MODE_CBC, iv).encrypt(pkcs7_pad(pt))
    return salt, iv, ct

def aes_decrypt(salt, iv, ct, pwd: str) -> bytes:
    key = derive_key(pwd, salt)
    return pkcs7_unpad(AES.new(key, AES.MODE_CBC, iv).decrypt(ct))

# ---------------- BMP ----------------
class BmpInfo:
    def __init__(self, w, h, off, stride):
        self.width, self.height, self.offset, self.rowstride = w, h, off, stride

def parse_bmp_header(b: bytes) -> BmpInfo:
    if b[:2] != b'BM': raise ValueError("Not BMP")
    off = int.from_bytes(b[10:14],'little')
    w = int.from_bytes(b[18:22],'little')
    h = abs(int.from_bytes(b[22:26],'little',signed=True))
    bpp = int.from_bytes(b[28:30],'little')
    comp = int.from_bytes(b[30:34],'little')
    if bpp!=24 or comp!=0: raise ValueError("Only 24-bit BMP")
    stride = ((w*3+3)//4)*4
    return BmpInfo(w,h,off,stride)

def iter_pixels(info:BmpInfo):
    for r in range(info.height):
        row = info.offset + r*info.rowstride
        for i in range(row,row+info.width*3): yield i

def bmp_capacity(info, lsb): return (info.width*info.height*3*lsb)//8

# ---------------- Conversion ----------------
def convert_to_bmp_bytes(file_storage):
    img = Image.open(file_storage).convert("RGB")
    buf = io.BytesIO(); img.save(buf,"BMP")
    return buf.getvalue()

# ---------------- Payload ----------------
def build_payload(text,f,enc_mode):
    # Determine mode based on what data is provided
    if f and f.filename and f.filename != 'blob':  # Ensure it's not a blob URL
        # File mode - read file data
        try:
            # Get file size first
            f.seek(0, 2)  # Seek to end
            file_size = f.tell()
            f.seek(0)  # Reset to beginning

            print(f"DEBUG: Processing file: {f.filename}, reported size: {file_size} bytes")

            # Read file data
            data = f.read()
            actual_size = len(data)

            print(f"DEBUG: Read {actual_size} bytes from file")

            if actual_size != file_size:
                print(f"WARNING: File size mismatch! Reported: {file_size}, Actual: {actual_size}")

            if actual_size == 0:
                raise ValueError("File is empty")

            return data, f.filename or "secret.bin", True
        except Exception as e:
            print(f"ERROR: Failed to read file: {str(e)}")
            raise ValueError(f"Failed to read file: {str(e)}")
    elif text and text.strip():
        # Text mode - encode text based on enc_mode
        print(f"DEBUG: Processing text: {len(text)} characters")
        if enc_mode==0: return text.encode(), "", False
        if enc_mode==1: return base64.b64encode(text.encode()), "", False
        if enc_mode==2: return binascii.hexlify(text.encode()), "", False
        if enc_mode==3: return ''.join(f"{ord(c):08b}" for c in text).encode(), "", False
    else:
        raise ValueError("No data provided - please enter text or select a file")

def assemble(encrypted,is_file,enc_mode,fname,data,pwd):
    flags=(1 if encrypted else 0)|(2 if is_file else 0)
    nameb=fname.encode() if is_file else b""
    parts=[MAGIC,bytes([flags]),bytes([enc_mode]),struct.pack('<H',len(nameb)),nameb]
    if encrypted:
        s,iv,ct=aes_encrypt(data,pwd)
        parts+=[s,iv,struct.pack('<I',len(ct)),ct]
    else:
        parts+=[struct.pack('<I',len(data)),data]
    blob=b''.join(parts); return blob,len(blob)

# ---------------- Bit ops ----------------
def to_bits(data:bytes): return ''.join(f"{b:08b}" for b in data)
def from_bits(bits:str):
    if len(bits)%8: bits+='0'*(8-len(bits)%8)
    return bytes(int(bits[i:i+8],2) for i in range(0,len(bits),8))

def embed(bmp,info,bits,lsb):
    out=bytearray(bmp);mask=0xFF^((1<<lsb)-1);i=0
    for idx in iter_pixels(info):
        if i>=len(bits): break
        chunk=bits[i:i+lsb].ljust(lsb,'0')
        out[idx]=(out[idx]&mask)|int(chunk,2);i+=lsb
    return bytes(out)

def extract(bmp,info,nbits,lsb):
    c=0
    for idx in iter_pixels(info):
        if c>=nbits: break
        val=bmp[idx]&((1<<lsb)-1)
        for ch in f"{val:0{lsb}b}":
            if c>=nbits: break
            yield ch; c+=1

# ---------------- Flask routes ----------------
@app.route('/')
def home(): return render_template('index.html')

@app.route('/encode')
def enc(): return render_template('encode.html')

@app.route('/decode')
def dec(): return render_template('decode.html')

@app.route('/api/calc_capacity',methods=['POST'])
def calc():
    try:
        bmp=convert_to_bmp_bytes(request.files['cover_img'])
        info=parse_bmp_header(bmp);lsb=int(request.form.get('lsb','2'))
        enc_mode=int(request.form.get('enc_mode','0'))
        text=request.form.get('payload_text','');f=request.files.get('payload_file')
        pwd=request.form.get('password','');enc=request.form.get('encrypt','false')=='true'
        data,fname,is_file=build_payload(text,f,enc_mode)
        blob,used=assemble(enc,is_file,enc_mode,fname,data,pwd)
        cap=bmp_capacity(info,lsb)
        return jsonify({'total':cap,'used':used,'remain':cap-used})
    except Exception as e: return jsonify({'error':str(e)}),400

@app.route('/api/embed',methods=['POST'])
def api_embed():
    try:
        print("DEBUG: Starting embed process")
        bmp=convert_to_bmp_bytes(request.files['cover_img'])
        print(f"DEBUG: Carrier image size: {len(bmp)} bytes")
        info=parse_bmp_header(bmp);lsb=int(request.form.get('lsb','2'))
        enc_mode=int(request.form.get('enc_mode','0'))
        text=request.form.get('payload_text','');f=request.files.get('payload_file')
        pwd=request.form.get('password','');enc=request.form.get('encrypt','false')=='true'

        print(f"DEBUG: Text length: {len(text) if text else 0}")
        print(f"DEBUG: File provided: {f.filename if f else 'None'}")

        data,fname,is_file=build_payload(text,f,enc_mode)
        print(f"DEBUG: Payload data size: {len(data)} bytes, is_file: {is_file}, filename: {fname}")

        blob,used=assemble(enc,is_file,enc_mode,fname,data,pwd)
        print(f"DEBUG: Assembled blob size: {len(blob)} bytes, used: {used}")

        cap=bmp_capacity(info,lsb)
        print(f"DEBUG: Carrier capacity: {cap} bytes")

        if used > cap:
            print(f"ERROR: Payload ({used} bytes) exceeds carrier capacity ({cap} bytes)")
            return jsonify({'error':'Too large'}),400

        print(f"DEBUG: Embedding {len(to_bits(blob))} bits into carrier")
        stego_bmp=embed(bmp,info,to_bits(blob),lsb)
        print(f"DEBUG: Stego BMP size: {len(stego_bmp)} bytes")

        # Convert to PNG for output
        img = Image.open(io.BytesIO(stego_bmp))
        buf = io.BytesIO()
        img.save(buf, format="PNG", optimize=True)
        buf.seek(0)

        print(f"DEBUG: Final PNG size: {len(buf.getvalue())} bytes")

        return send_file(buf, mimetype='image/png',
                         as_attachment=True, download_name='stego.png')
    except Exception as e:
        print(f"DEBUG: Error in embed: {str(e)}")
        return jsonify({'error':str(e)}),400

@app.route('/api/extract',methods=['POST'])
def api_extract():
    try:
        bmp=convert_to_bmp_bytes(request.files['stego_img'])
        info=parse_bmp_header(bmp);lsb=int(request.form.get('lsb','2'));pwd=request.form.get('password','')
        bits=extract(bmp,info,info.width*info.height*3*lsb,lsb)
        def rb(n): return from_bits(''.join(next(bits) for _ in range(n)))
        if rb(32)!=MAGIC: return jsonify({'error':'No payload'}),400
        flags=rb(8)[0];enc=flags&1;is_file=flags&2;enc_mode=rb(8)[0]
        name_len=struct.unpack('<H',rb(16))[0];name=rb(name_len*8).decode() if name_len else ""
        salt=iv=b""; 
        if enc: salt,iv=rb(128)[:16],rb(128)[16:]
        data_len=struct.unpack('<I',rb(32))[0];data=rb(data_len*8)[:data_len]
        if enc: data=aes_decrypt(salt,iv,data,pwd)
        if is_file: return jsonify({'type':'file','name':name,'b64':base64.b64encode(data).decode()})
        if enc_mode==1: data=base64.b64decode(data)
        if enc_mode==2: data=binascii.unhexlify(data)
        if enc_mode==3: 
            bits_str=data.decode(); data=bytes(int(bits_str[i:i+8],2) for i in range(0,len(bits_str),8))
        return jsonify({'type':'text','text':data.decode(errors="replace")})
    except Exception as e: return jsonify({'error':str(e)}),400

if __name__=="__main__": app.run(debug=True)
