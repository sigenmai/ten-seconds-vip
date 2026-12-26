"""VRChatの名前の読み取りと、読めない形への変換"""
import hashlib, re, unicodedata

OPEN = re.compile(r"[\s　]+[（(]?(公開|公开|public)[)）]?$", re.I)
NAME = re.compile(r"^(?:vrchat\s*)?(?:name|名前|なまえ|名字|名称)(?:[\s　]*[:：=＝][\s　]*|[\s　]+)(.+)$", re.I)
SHOW, HIDE = {"公開", "公开", "public"}, {"非公開", "非公开", "不公开", "private"}
SAMPLE = {"新しい名前", "正しい名前", "your new name", "correct name", "新名称", "正确名称"}   # 案内文の例を、そのまま写した物

# VRChat は、名前の中の記号を、見た目の似た別の字に置きかえて見せる。Discord にふつうの記号で書いても合うように、両方をふつうの記号にそろえる
LOOK = dict(zip("＠＃＄％＆＝＋⁄＼;˸‚？ǃ＂≺≻․＾｛｝［］（）｜∗！，．：；／＇＊～", "@#$%&=+/\\;:,?!\"<>.^{}[]()|*!,.:;/'*~"))


def canon(name):
    """大文字と小文字のちがいも、合うことにする（A〜Z だけ）。ワールド側の ChikaVip.Canon と同じ計算"""
    s = "".join(LOOK.get(c, c) for c in unicodedata.normalize("NFC", name))
    return "".join(chr(ord(c) + 32) if "A" <= c <= "Z" else c for c in s).strip()


def key(salt, name):
    return hashlib.sha256((salt + "\n" + canon(name)).encode()).hexdigest()[:16]


def bare(s):
    return unicodedata.normalize("NFC", s or "").strip().strip("`*_\"「」『』").strip()


def clean(s):
    """書きこみから VRChat の名前だけを取り出す。2行以上、長すぎる物、メンションや URL、質問は使わない。(名前, 板に出すか)"""
    s = bare(s)
    show = bool(OPEN.search(s))
    if show:
        s = OPEN.sub("", s).strip()
    ok = s and "\n" not in s and 2 <= len(s) <= 40 and not re.search(r"https?://|<[@#:]|[?？。]$", s) and s.lower() not in SAMPLE | SHOW | HIDE
    return (s if ok else ""), show and bool(ok)


def read(s):
    """部屋の書きこみの意味。("name", 名前, 板) か ("show",) か ("hide",) か ("text",)。cmd は「名前：」と書いてあったか"""
    s = bare(s)
    if s.lower() in SHOW:
        return ("show",)
    if s.lower() in HIDE:
        return ("hide",)
    m = NAME.match(s)
    if m:
        n, show = clean(m[1])
        return ("name", n, show, True)
    n, show = clean(s)
    return ("name", n, show, False) if n else ("text",)
