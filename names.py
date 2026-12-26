"""VRChatの名前を、読めない形に変える。ワールド側の ChikaVip.Canon と、desk/worker.js の canon と同じ計算"""
import hashlib, unicodedata

# VRChat は、名前の中の記号を、見た目の似た別の字に置きかえて見せる。ふつうの記号で書いても合うように、両方をふつうの記号にそろえる
LOOK = dict(zip("＠＃＄％＆＝＋⁄＼;˸‚？ǃ＂≺≻․＾｛｝［］（）｜∗！，．：；／＇＊～", "@#$%&=+/\\;:,?!\"<>.^{}[]()|*!,.:;/'*~"))


def canon(name):
    """大文字と小文字のちがいも、合うことにする（A〜Z だけ）"""
    s = "".join(LOOK.get(c, c) for c in unicodedata.normalize("NFC", name))
    return "".join(chr(ord(c) + 32) if "A" <= c <= "Z" else c for c in s).strip()


def key(salt, name):
    return hashlib.sha256((salt + "\n" + canon(name)).encode()).hexdigest()[:16]
