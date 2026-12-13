"""Generate tiny, unsigned test containers. No console files or persistent keys."""
import os
from hashlib import sha256
from struct import pack, pack_into


def pfs(files):
    names = entries = body = b""
    for name,data in files.items():
        entries += pack("<QQII",len(body),len(data),len(names),0)
        names += name.encode()+b"\0"
        body += data
    names += bytes(-(len(names)+len(entries))%16)
    return pack("<4sIII",b"PFS0",len(files),len(names),0)+entries+names+body


def romfs(data):
    sentinel = 0xffffffff
    directory = pack("<6I",0,sentinel,sentinel,0,sentinel,0)
    file = pack("<IIQQII",0,sentinel,0,len(data),sentinel,8)+b"note.txt"
    return (pack("<10Q",80,544,4,548,24,572,4,576,40,512)+bytes(432)+data.ljust(32,b"\0")+bytes(4)+directory+bytes(4)+file)


def nca(key, content, title, parts):
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
    header = bytearray(3072)
    body = b""
    for i, (kind,data) in parts.items():
        start = 6+len(body)//512
        body += data + bytes(-len(data)%512)
        pack_into("<IIB",header,0x240+16*i,start,6+len(body)//512,1)
        section = pack("<HBBB",2,kind,1,1)+bytes(507)
        header[1024+i*512:1536+i*512] = section
        header[640+i*32:672+i*32] = sha256(section).digest()
    pack_into("<4sBBBBQQ",header,512,b"NCA3",0,content,0,0,len(header)+len(body),title)
    out = b""
    for i in range(6):
        cipher = Cipher(algorithms.AES(key),modes.XTS(i.to_bytes(16,"big"))).encryptor()
        out += cipher.update(header[i*512:(i+1)*512])+cipher.finalize()
    return out+body


APP = 0x0100000000AB0000


def generate(folder):
    key = os.urandom(32)
    (folder/"test.keys").write_text("header_key = "+key.hex()+"\n")
    for num, name in enumerate(("Sample Game","Patch","Extra One","Extra Two")):
        kind = [128,129,130,130][num]
        title = APP+[0,0x800,0x1001,0x1002][num]
        parts = {0:(0,romfs(name.encode()))}
        if num < 2:
            parts[1] = (1,pfs({"logo.png":b"logo"}))
            parts[2] = (1,pfs({"main":name.encode(),"main.npdm":b"test"}))
        archive = nca(key,0 if num<2 else 5,APP if num<2 else title,parts)
        if num==0:
            (folder/"Sample.nca").write_bytes(archive)
        digest = sha256(archive).digest()
        record = digest+digest[:16]+len(archive).to_bytes(6,"little")+bytes([1 if num<2 else 2,0])
        ext = pack("<Q",APP if num else APP+0x800)+bytes(16 if num==1 else 8)
        cnmt = pack("<QIBxHH14x",title,int(num==1)*65536,kind,len(ext),1)+ext+record
        meta = nca(key,1,title,{0:(1,pfs({"sample.cnmt":cnmt+sha256(cnmt).digest()}))})
        (folder/(name+".nsp")).write_bytes(pfs({digest[:16].hex()+".nca":archive,sha256(meta).hexdigest()[:32]+".cnmt.nca":meta}))
