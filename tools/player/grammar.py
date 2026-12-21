"""Common spoken-Japanese grammar patterns, found automatically in each subtitle line.

Each line is turned into a string of tokens  " surface/lemma/pos/form surface/lemma/pos/form ..."
(UniDic analysis from fugashi) and every pattern is a regex over that string.
The explanation (vi) is shown in the player's "Phân tích" tab.
"""
import re

ANY = r'[^/\s]*'


def t(surface=ANY, lemma=ANY, pos=ANY, form=ANY):
    """One token. Patterns are built by concatenating t(...) calls (= consecutive tokens)."""
    return rf'(?:^| )(?:{surface})/(?:{lemma})/(?:{pos})/(?:{form})(?= |$)'


TE = t(lemma='て', pos='助詞')                              # て / で / ちゃ / じゃ
END = r'(?= ' + ANY + '/' + ANY + '/補助記号/' + ANY + '|$)'    # followed by punctuation or end of line

# id, name, level, explanation, regex
PATTERNS = [
    ('te_iru', '～ている / ～てる', 'N5', 'Đang làm gì đó, hoặc trạng thái kéo dài sau khi việc đã xảy ra (đang mặc, đã đến rồi...). Văn nói hay rút gọn thành ～てる.',
     TE + t(lemma='居る|いる') + '|' + t(lemma='てる|でる', pos='助動詞')),
    ('te_shimau', '～てしまう / ～ちゃう', 'N4', 'Làm xong hẳn, hoặc lỡ làm (tiếc nuối): "...mất rồi". Văn nói: ～ちゃう / ～じゃう.',
     TE + t(lemma='仕舞う') + '|' + t(lemma='ちゃう|じゃう|ちまう|ちゃる', pos='助動詞')),
    ('te_kudasai', '～てください', 'N5', 'Lịch sự nhờ/bảo ai làm gì: "hãy... / làm ơn...".',
     TE + t(lemma='下さる', form='命令形')),
    ('te_kureru', '～てくれる', 'N4', 'Ai đó làm gì CHO MÌNH (mình được lợi). くれ / くれよ ở cuối câu = "...cho tớ đi".',
     TE + t(lemma='呉れる')),
    ('te_ageru', '～てあげる', 'N4', 'Mình làm gì CHO NGƯỜI KHÁC.',
     TE + t(lemma='上げる')),
    ('te_morau', '～てもらう', 'N4', 'Được ai đó làm cho / nhờ ai đó làm.',
     TE + t(lemma='貰う|頂く')),
    ('te_oku', '～ておく / ～とく', 'N4', 'Làm sẵn, làm trước để chuẩn bị; hoặc để nguyên như vậy.',
     TE + t(lemma='置く') + '|' + t(lemma='とく|どく', pos='助動詞')),
    ('te_miru', '～てみる', 'N4', 'Thử làm gì đó.',
     TE + t(lemma='見る')),
    ('te_iku', '～ていく', 'N4', 'Làm rồi đi; hoặc thay đổi dần từ bây giờ về sau.',
     TE + t(lemma='行く')),
    ('te_kuru', '～てくる', 'N4', 'Làm rồi quay lại; hoặc thay đổi dần cho tới bây giờ; hoặc hướng về phía người nói.',
     TE + t(lemma='来る')),
    ('te_mo_ii', '～てもいい', 'N4', 'Được phép làm: "...cũng được / ...được không?".',
     TE + t(lemma='も') + t(lemma='良い|いい')),
    ('te_wa_dame', '～ては(ちゃ)だめ / いけない', 'N4', 'Không được làm (cấm).',
     '(?:' + TE + t(lemma='は') + '|' + t(surface='ちゃ|じゃ|ちゃあ', lemma='て') + ')' + t(lemma='駄目|行ける|いける|成る')),
    ('nakereba', '～なければ / なきゃ / なくちゃ', 'N4', 'Phải làm: "...phải...". (Gốc: ～なければならない; văn nói cắt còn なきゃ, なくちゃ.)',
     t(lemma='ない', pos='助動詞', form='仮定形' + ANY) + '|' + t(surface='なく', lemma='ない') + t(surface='ちゃ|ちゃあ|っちゃ|ては', lemma='て|は')),
    ('naide', '～ないで', 'N4', '"Đừng..." (ở cuối câu), hoặc "mà không...".',
     t(lemma='ない', pos='助動詞') + t(surface='で', pos='助詞')),
    ('tai', '～たい', 'N5', 'Muốn làm gì.',
     t(lemma='たい', pos='助動詞')),
    ('nai', '～ない (phủ định)', 'N5', 'Thể phủ định thân mật: "không...".',
     t(lemma='ない|ぬ|ず', pos='助動詞')),
    ('ta', '～た (quá khứ)', 'N5', 'Thể quá khứ thân mật: "đã...".',
     t(lemma='た', pos='助動詞', form='終止形' + ANY + '|連体形' + ANY)),
    ('tara', '～たら', 'N4', '"Nếu... thì" / "Khi... thì". Cuối câu: ～たら？ = "...thì sao? / ...đi" (gợi ý).',
     t(lemma='た', pos='助動詞', form='仮定形' + ANY)),
    ('ba', '～ば', 'N4', 'Điều kiện: "nếu... thì".',
     t(pos='動詞|形容詞|助動詞', form='仮定形' + ANY) + t(lemma='ば', pos='助詞')),
    ('volitional', '～う / ～よう / ～ましょう', 'N4', 'Rủ rê "...nhé / ...thôi" hoặc ý định "định...".',
     t(pos='動詞', form='意志推量形') + '|' + t(lemma='ます', form='意志推量形')),
    ('masu', '～ます (lịch sự)', 'N5', 'Đuôi lịch sự của động từ.',
     t(lemma='ます', pos='助動詞')),
    ('desu', '～です (lịch sự)', 'N5', 'Đuôi lịch sự: "là...".',
     t(lemma='です', pos='助動詞')),
    ('passive', '～れる / ～られる', 'N4', 'Bị động ("bị..."), khả năng ("có thể..."), hoặc kính ngữ.',
     t(lemma='れる|られる', pos='助動詞')),
    ('causative', '～せる / ～させる', 'N4', 'Sai khiến / cho phép: "bắt (ai) làm, cho (ai) làm".',
     t(lemma='せる|させる', pos='助動詞')),
    ('nasai', '～なさい', 'N5', 'Mệnh lệnh nhẹ của người trên (bố mẹ, thầy cô): "...đi!".',
     t(lemma='為さる', form='命令形')),
    ('nagara', '～ながら', 'N4', 'Vừa... vừa....',
     t(lemma='ながら', pos='助詞')),
    ('sou_look', '～そう (trông có vẻ)', 'N4', 'Trông có vẻ..., sắp....',
     t(form='語幹' + ANY + '|連用形' + ANY) + t(lemma='そう', pos='形状詞')),
    ('sou_hear', '～そうだ (nghe nói)', 'N4', 'Nghe nói là....',
     t(form='終止形' + ANY) + t(lemma='そう', pos='形状詞|名詞')),
    ('rashii', '～らしい', 'N4', 'Hình như..., nghe nói...; hoặc "đúng kiểu...".',
     t(lemma='らしい', pos='助動詞|形容詞')),
    ('mitai', '～みたい', 'N4', 'Giống như..., hình như....',
     t(lemma='みたい', pos='形状詞')),
    ('kamoshirenai', '～かもしれない', 'N4', 'Có lẽ..., không chừng....',
     t(lemma='か') + t(lemma='も') + t(lemma='知れる')),
    ('darou', '～だろう / ～でしょう', 'N4', 'Phỏng đoán "chắc là...", hoặc hỏi lại "...phải không?".',
     t(lemma='だ|です', form='意志推量形')),
    ('noda', '～んだ / ～のだ', 'N4', 'Giải thích, nêu lý do hoặc nhấn mạnh cảm xúc. ～んですか = hỏi để hiểu tình huống.',
     t(surface='の|ん', lemma='の', pos='助詞') + t(lemma='だ|です', pos='助動詞')),
    ('kara', '～から', 'N5', 'Sau mệnh đề: "vì..." (lý do). Sau danh từ: "từ...".',
     t(lemma='から', pos='助詞')),
    ('node', '～ので', 'N4', 'Vì..., nên... (khách quan, lịch sự hơn から).',
     t(lemma='の', pos='助詞') + t(surface='で', lemma='だ', pos='助動詞')),
    ('kedo', '～けど / けれど', 'N4', '"Nhưng..."; cuối câu = nói lửng, mềm giọng.',
     t(lemma='けれど|けど|けども|けれども', pos='助詞')),
    ('noni', '～のに', 'N4', '"Vậy mà..., thế mà..." (trái ý, bực bội); hoặc "để...".',
     t(pos='動詞|形容詞|助動詞', form='連体形' + ANY) + t(lemma='の', pos='助詞') + t(surface='に', lemma='に')),
    ('bakari', '～ばかり / ばっかり', 'N4', '"Toàn là..., chỉ toàn...". Vた+ばかり = vừa mới....',
     t(lemma='ばかり', pos='助詞')),
    ('sugiru', '～すぎる', 'N4', 'Quá..., ...quá mức.',
     t(form='連用形' + ANY + '|語幹' + ANY) + t(lemma='過ぎる')),
    ('koto_dekiru', '～ことができる', 'N4', 'Có thể làm....',
     t(lemma='事') + t(lemma='が') + t(lemma='出来る')),
    ('koto_aru', '～ことがある', 'N4', 'Đã từng... (Vた) / thỉnh thoảng có khi... (Vる).',
     t(lemma='事') + t(lemma='が') + t(lemma='有る|ある')),
    ('tsumori', '～つもり', 'N4', 'Định..., có ý định....',
     t(lemma='積もり|積り')),
    ('hazu', '～はず', 'N4', 'Chắc chắn là..., lẽ ra....',
     t(lemma='筈')),
    ('tte', '～って', 'N4', 'Văn nói: trích dẫn "(nói) là..."; "nghe nói..."; hoặc thay cho は: "...thì".',
     t(lemma='って', pos='助詞')),
    ('ja_nai', '～じゃない', 'N5', '"Không phải là..."; lên giọng cuối câu = "chẳng phải... sao!".',
     t(surface='じゃ|では', lemma='だ') + t(lemma='無い|ない')),
    ('ppanashi', '～っぱなし', 'N3', 'Để nguyên (làm xong rồi bỏ đó, không dọn).',
     t(lemma='放し', pos='接尾辞')),
    ('yo', 'よ (cuối câu)', 'N5', 'Nhấn mạnh, báo cho người nghe điều họ chưa biết: "...đấy!".',
     t(lemma='よ', pos='助詞') + END),
    ('ne', 'ね (cuối câu)', 'N5', 'Tìm sự đồng tình: "...nhỉ / ...nhé".',
     t(lemma='ね', pos='助詞') + END),
    ('zo', 'ぞ / ぜ (cuối câu)', 'N4', 'Nhấn mạnh mạnh, giọng con trai: "...đấy!", "...nào!".',
     t(lemma='ぞ|ぜ', pos='助詞') + END),
    ('kana', 'かな (cuối câu)', 'N4', 'Tự hỏi: "không biết... nhỉ?".',
     t(lemma='か') + t(lemma='な', pos='助詞') + END),
]

_COMPILED = [(pid, re.compile(rx)) for pid, _n, _l, _v, rx in PATTERNS]


def token_string(tokens):
    """tokens: [(surface, lemma, pos, form)] -> the string the patterns run on."""
    return ' '.join(f"{s.replace('/', '／').replace(' ', '')}/{l}/{p}/{f}" for s, l, p, f in tokens if p != '空白' and s.strip())


def find(tokens):
    """-> list of pattern ids found in this line, in pattern order."""
    s = token_string(tokens)
    found = [pid for pid, rx in _COMPILED if rx.search(s)]
    hidden = {h for pid in found for h in IMPLIES.get(pid, ())}
    return [pid for pid in found if pid not in hidden]


# a pattern that already contains another one hides it (なきゃ already says "phải", no need for "phủ định")
IMPLIES = {'nakereba': ['nai'], 'naide': ['nai'], 'kamoshirenai': ['nai'], 'ja_nai': ['nai']}


def definitions():
    return {pid: {'name': n, 'level': lv, 'vi': vi} for pid, n, lv, vi, _ in PATTERNS}
