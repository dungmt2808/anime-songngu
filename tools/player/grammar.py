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
     t(form='終止形' + ANY + '|連体形' + ANY) + t(lemma='そう', pos='名詞')),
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
    # ---- added 2026-12: more N5-N4, and N3-N2 for learners past N4 ----
    ('tame', '～ために', 'N4', 'Để... (mục đích); vì... (lý do).',
     t(surface='ため|為', lemma='為') + '(?:' + t(lemma='に|だ') + ')?'),
    ('te_hoshii', '～てほしい', 'N4', 'Muốn người khác làm gì (cho mình).',
     TE + t(lemma='欲しい')),
    ('te_kara', '～てから', 'N5', 'Sau khi... rồi mới....',
     TE + t(lemma='から', pos='助詞')),
    ('mae_ni', '～前に', 'N5', 'Trước khi....',
     t(pos='動詞', form='連体形' + ANY + '|終止形' + ANY) + t(lemma='前') + t(lemma='に')),
    ('dake', '～だけ', 'N5', 'Chỉ..., chỉ có....',
     t(lemma='だけ', pos='助詞')),
    ('shika_nai', '～しか～ない', 'N4', 'Chỉ... (mà thôi), luôn đi với thể phủ định.',
     t(lemma='しか', pos='助詞') + r'(?: [^ ]+){0,3}?' + t(lemma='無い|ない')),
    ('na_kinshi', '～な (cấm)', 'N4', 'Cấm, ra lệnh mạnh: "Đừng...!", "Không được...!".',
     t(pos='動詞', form='終止形' + ANY) + t(lemma='な', pos='助詞') + END),
    ('nai_to', '～ないと (いけない)', 'N4', '"Phải..." (cắt ngắn của ～ないといけない); hoặc "nếu không... thì".',
     t(lemma='ない', pos='助動詞') + t(lemma='と', pos='助詞') + '(?:' + t(lemma='行く|駄目|成る') + '(?:' + t(lemma='ない|無い') + ')?)?'),
    ('hou_ga_ii', '～ほうがいい', 'N4', 'Nên... thì hơn (khuyên).',
     t(surface='ほう|方', lemma='方') + t(lemma='が') + t(lemma='良い|いい')),
    ('you_ni_naru', '～ようになる', 'N4', 'Trở nên..., bắt đầu (làm được)....',
     t(lemma='様') + t(lemma='に|だ') + t(lemma='成る')),
    ('you_ni_suru', '～ようにする', 'N3', 'Cố gắng (để)..., lo sao cho....',
     t(lemma='様') + t(lemma='に|だ') + t(lemma='為る')),
    ('koto_ni_suru', '～ことにする / ことになる', 'N4', 'ことにする: quyết định...; ことになる: được quyết định là..., hóa ra là....',
     t(lemma='事') + t(lemma='に') + t(lemma='為る|成る')),
    ('ka_douka', '～かどうか', 'N4', '"...hay không".',
     t(lemma='か') + t(lemma='どう') + t(lemma='か')),
    ('shi', '～し (nêu lý do)', 'N4', '"...nữa, lại còn..." (kể ra vài lý do).',
     t(lemma='し', pos='助詞')),
    ('temo', '～ても / ～でも', 'N4', '"Dù... cũng...", "...cũng được".',
     TE + t(lemma='も')),
    ('ba_ii', '～ばいい / ～たらいい', 'N4', 'Chỉ cần... là được; "...thì sao?" (hỏi cách). ～ばよかった = giá mà... (tiếc).',
     '(?:' + t(lemma='ば', pos='助詞') + '|' + t(lemma='た', form='仮定形' + ANY) + ')' + t(lemma='良い|いい')),
    ('yasui', '～やすい / ～にくい', 'N4', 'Dễ... / khó... (làm).',
     t(lemma='易い|難い', pos='接尾辞')),
    ('hajimeru', '～はじめる / おわる / つづける', 'N4', 'Bắt đầu... / ...xong / ...tiếp. ～だす: bỗng bắt đầu....',
     t(pos='動詞', form='連用形' + ANY) + t(lemma='始める|終わる|続ける|出す')),
    ('te_aru', '～てある', 'N4', 'Đã được... sẵn (ai đó làm, kết quả còn đó).',
     TE + t(lemma='有る|ある')),
    ('you_to_suru', '～ようとする', 'N3', 'Định..., sắp..., cố....',
     t(form='意志推量形') + t(lemma='と', pos='助詞') + t(lemma='為る')),
    ('koto_wa_nai', '～ことはない', 'N3', 'Không cần phải....',
     t(pos='動詞', form='連体形' + ANY) + t(lemma='事') + t(lemma='は') + t(lemma='無い|ない')),
    ('wake', '～わけ', 'N3', 'わけがない: không thể nào...; わけじゃない: không hẳn là...; わけにはいかない: không thể (làm thế) được; わけだ: thảo nào, nghĩa là....',
     t(lemma='訳')),
    ('zuni', '～ずに', 'N3', 'Mà không..., không... mà... (= ～ないで).',
     t(lemma='ず', pos='助動詞') + t(lemma='に')),
    ('kuse_ni', '～くせに', 'N3', '"Vậy mà..., đã... lại còn..." (trách móc, coi thường).',
     t(lemma='癖') + t(lemma='に')),
    ('sei', '～せいで / せいだ', 'N3', 'Tại..., do... (lý do dẫn tới chuyện xấu).',
     t(lemma='所為')),
    ('okage', '～おかげで', 'N3', 'Nhờ... (lý do dẫn tới chuyện tốt).',
     t(lemma='御陰|お陰')),
    ('ni_chigainai', '～に違いない', 'N3', 'Chắc chắn là....',
     t(lemma='に') + t(lemma='違い') + t(lemma='無い|ない')),
    ('kke', '～っけ', 'N3', '"...nhỉ?", cố nhớ lại điều gì.',
     t(lemma='け', pos='助詞')),
    ('sae', '～さえ', 'N3', 'Ngay cả...; ～さえ～ば = chỉ cần... là....',
     t(lemma='さえ', pos='助詞')),
    ('nanka', '～なんか / ～なんて', 'N3', '"...như là..." (coi nhẹ, chê bai: "cái thứ..."); なんて ở cuối = "...gì chứ!", "thật là...!".',
     t(lemma='なんか|なんて', pos='助詞')),
    ('tokoro', '～ところ', 'N3', 'Đúng lúc: Vる+ところ sắp..., Vている+ところ đang..., Vた+ところ vừa mới....',
     t(pos='動詞|助動詞', form='連体形' + ANY + '|終止形' + ANY) + t(surface='ところ|とこ', lemma='所')),
    ('tsuide', '～ついでに', 'N3', 'Nhân tiện..., tiện thể....',
     t(lemma='序で') + t(lemma='に')),
    ('tabi', '～たびに', 'N3', 'Mỗi lần....',
     t(surface='たび|度', lemma='度') + t(lemma='に')),
    ('tamaranai', '～てたまらない / てしょうがない', 'N3', '"...không chịu nổi", "...vô cùng".',
     TE + '(?:' + t(lemma='堪る') + '|' + t(lemma='仕様') + t(lemma='が') + ')' + t(lemma='ない|無い')),
    ('hodo', '～ほど', 'N3', 'Đến mức...; ～ほど～ない = không... bằng.',
     t(lemma='ほど', pos='助詞')),
    ('gachi', '～がち / だらけ / っぽい', 'N3', 'がち: hay bị...; だらけ: đầy, toàn là...; っぽい: trông như..., hơi....',
     t(lemma='勝ち|だらけ|ぽい', pos='接尾辞')),
    ('furi', '～ふりをする', 'N3', 'Giả vờ....',
     t(lemma='振り') + t(lemma='を') + t(lemma='為る')),
    ('totan', '～たとたん', 'N3', 'Vừa... thì ngay lập tức....',
     t(lemma='途端')),
    ('kawari', '～かわりに', 'N3', 'Thay vì..., thay cho...; bù lại....',
     t(lemma='代わり') + t(lemma='に')),
    ('beki', '～べき', 'N3', 'Nên..., phải... (theo lẽ phải).',
     t(lemma='べし')),
    ('mon', '～もん / ～もの (cuối câu)', 'N3', '"Vì... mà" (biện hộ, nũng nịu).',
     t(lemma='もの', pos='助詞')),
    ('ni_tsuite', '～について', 'N3', 'Về..., liên quan đến....',
     t(lemma='に') + t(lemma='付く|つく') + TE),
    ('mono_ka', '～もんか / ～ものか', 'N2', '"Đời nào...!", quyết không làm.',
     t(surface='もん|もの', lemma='物') + t(lemma='か', pos='助詞') + END),
    ('kkonai', '～っこない', 'N2', 'Không đời nào..., không thể nào....',
     t(lemma='っこ', pos='接尾辞') + t(lemma='無い|ない')),
    ('shouganai', '～(は)しょうがない', 'N3', 'Hết cách, đành chịu, không làm gì khác được. しょうがないなあ = "chịu cậu luôn".',
     t(surface='しょう|しよう|しょー', lemma='仕様') + t(lemma='が') + t(lemma='無い|ない')),
    ('ni_kimatteru', '～に決まっている', 'N2', 'Chắc chắn là..., đương nhiên là....',
     t(lemma='に') + t(lemma='決まる')),
]

_COMPILED = [(pid, re.compile(rx)) for pid, _n, _l, _v, rx in PATTERNS]


def token_string(tokens):
    """tokens: [(surface, lemma, pos, form)] -> the string the patterns run on."""
    return _string(tokens)[0]


def _string(tokens):
    parts, where, pos = [], [], 0
    for i, (s, l, p, f) in enumerate(tokens):
        if p == '空白' or not s.strip():
            continue
        piece = f"{s.replace('/', '／').replace(' ', '')}/{l}/{p}/{f}"
        if parts:
            pos += 1
        where.append((pos, pos + len(piece), i))
        parts.append(piece)
        pos += len(piece)
    return ' '.join(parts), where


def _fits(pid, tokens, a, b):
    """Looks at the words around a match: what the pattern itself must not underline."""
    real = lambda i: 0 <= i < len(tokens) and tokens[i][2] != '空白' and tokens[i][0].strip()
    i, j = a - 1, b + 1
    while 0 <= i and not real(i):
        i -= 1
    before = tokens[i] if i >= 0 else ('', '', '', '')              # the word before, past any space
    after = tokens[j] if real(j) else ('', '', '', '')
    if pid == 'sou_hear':                                          # not そうだ そうだ！ / なんだ そうだったのか
        return all(real(k) for k in range(a, b + 1)) and before[0] not in ('そう', 'なん', '何') \
            and after[1] in ('だ', 'です', 'よ', 'ね', 'な')
    if pid == 'sou_look':                                          # あら そうなの？
        return all(real(k) for k in range(a, b + 1)) and tokens[a][0] != 'あら'
    if pid == 'passive':                                           # そ～れ！
        return before[2] in ('動詞', '助動詞', '接尾辞') or before[1] == 'て'       # かわいがられる, 言ってられない
    if pid == 'nai':                                               # ウッフ～ン
        return before[2] in ('動詞', '助動詞', '形容詞')
    if pid == 'tabi':                                              # 一度に、34度に
        return before[2] in ('動詞', '助動詞') or before[0] == 'の'
    if pid == 'ni_tsuite':                                         # 目が前についている
        return after[1] not in ('居る', '上げる', '来る', '行く', '呉れる', 'は') or after[0] == 'は'
    if pid == 'yasui':                                             # 自分でもにくい (憎い)
        return before[2] in ('動詞', '助動詞')
    if pid in ('you_ni_suru', 'you_ni_naru'):                      # 石のようにする
        return before[2] in ('動詞', '助動詞')
    if pid == 'koto_aru':                                          # 相談したい事がある
        return before[2] in ('動詞', '助動詞') and before[1] != 'たい'
    if pid == 'tamaranai':                                         # こう暗くちゃしょうがない
        return tokens[a][0] in ('て', 'で')
    if pid == 'tara':                                              # く～だらない
        return before[2] in ('動詞', '助動詞', '形容詞')
    return True


def spans(tokens):
    """-> [(pattern id, first token, last token + 1)], every place a pattern is found, in pattern order.
    Token numbers count all the tokens given. A pattern inside a longer one that says more is left out."""
    s, where = _string(tokens)
    out = []
    for pid, rx in _COMPILED:
        for m in rx.finditer(s):
            a = m.start() + (1 if s[m.start():m.start() + 1] == ' ' else 0)
            hit = [i for x, y, i in where if x < m.end() and y > a]
            if hit and _fits(pid, tokens, hit[0], hit[-1]):
                out.append((pid, hit[0], hit[-1] + 1))
    found = {pid for pid, _, _ in out}
    hidden = {h for pid in found for h in IMPLIES.get(pid, ())}
    return [x for x in out if x[0] not in hidden]


def find(tokens):
    """-> list of pattern ids found in this line, in pattern order."""
    return list(dict.fromkeys(pid for pid, _, _ in spans(tokens)))


# a pattern that already contains another one hides it (なきゃ already says "phải", no need for "phủ định")
IMPLIES = {'nakereba': ['nai'], 'naide': ['nai'], 'kamoshirenai': ['nai'], 'ja_nai': ['nai'],
           'nai_to': ['nai'], 'zuni': ['nai'], 'tamaranai': ['nai', 'temo', 'shouganai'], 'te_mo_ii': ['temo'],
           'ba_ii': ['ba', 'tara'], 'you_to_suru': ['volitional'], 'shika_nai': [], 'ni_chigainai': [],
           'koto_wa_nai': [], 'kkonai': []}


# a few words shown under the pattern in the subtitle (the full explanation is in vi)
SHORT = {
    'shouganai': 'đành chịu',
    'te_iru': 'đang…',
    'te_shimau': '…mất rồi',
    'te_kudasai': 'hãy…',
    'te_kureru': 'làm cho mình',
    'te_ageru': 'làm cho (ai)',
    'te_morau': 'được ai làm cho',
    'te_oku': 'làm sẵn',
    'te_miru': 'thử…',
    'te_iku': '…dần, rồi đi',
    'te_kuru': '…dần, rồi đến',
    'te_mo_ii': '…cũng được',
    'te_wa_dame': 'không được…',
    'nakereba': 'phải…',
    'naide': 'đừng…',
    'tai': 'muốn…',
    'nai': 'không…',
    'ta': 'đã…',
    'tara': 'nếu… thì',
    'ba': 'nếu… thì',
    'volitional': '…nhé, định…',
    'masu': '(lịch sự)',
    'desu': 'là (lịch sự)',
    'passive': 'bị / được / có thể',
    'causative': 'bắt / cho làm',
    'nasai': '…đi! (bảo)',
    'nagara': 'vừa… vừa',
    'sou_look': 'trông có vẻ',
    'sou_hear': 'nghe nói',
    'rashii': 'hình như',
    'mitai': 'giống như',
    'kamoshirenai': 'có lẽ',
    'darou': 'chắc là',
    'noda': '(giải thích)',
    'kara': 'vì / từ',
    'node': 'vì… nên',
    'kedo': 'nhưng',
    'noni': 'vậy mà',
    'bakari': 'toàn là',
    'sugiru': 'quá…',
    'koto_dekiru': 'có thể…',
    'koto_aru': 'đã từng / có khi',
    'tsumori': 'định…',
    'hazu': 'chắc chắn, lẽ ra',
    'tte': 'rằng / nghe nói',
    'ja_nai': 'không phải…',
    'ppanashi': 'để nguyên',
    'yo': '…đấy',
    'ne': '…nhỉ',
    'zo': '…đấy!',
    'kana': 'không biết… nhỉ',
    'tame': 'để / vì', 'te_hoshii': 'muốn (ai) làm',
    'te_kara': 'sau khi…',
    'mae_ni': 'trước khi…',
    'dake': 'chỉ',
    'shika_nai': 'chỉ…',
    'na_kinshi': 'đừng…!',
    'nai_to': 'phải…',
    'hou_ga_ii': 'nên…',
    'you_ni_naru': 'trở nên…',
    'you_ni_suru': 'cố để…',
    'koto_ni_suru': 'quyết định…',
    'ka_douka': '…hay không',
    'shi': '…lại còn',
    'temo': 'dù… cũng',
    'ba_ii': '…là được',
    'yasui': 'dễ / khó…',
    'hajimeru': 'bắt đầu / xong…',
    'te_aru': 'đã… sẵn',
    'you_to_suru': 'định…',
    'koto_wa_nai': 'không cần…',
    'wake': 'lẽ nào / nghĩa là',
    'zuni': 'mà không…',
    'kuse_ni': 'vậy mà còn…',
    'sei': 'tại…',
    'okage': 'nhờ…',
    'ni_chigainai': 'chắc chắn',
    'kke': '…nhỉ? (nhớ lại)',
    'sae': 'ngay cả / chỉ cần',
    'nanka': 'cái thứ…',
    'tokoro': 'đúng lúc…',
    'tsuide': 'nhân tiện',
    'tabi': 'mỗi lần',
    'tamaranai': '…vô cùng',
    'hodo': 'đến mức',
    'gachi': 'hay / đầy / như',
    'furi': 'giả vờ',
    'totan': 'vừa… thì',
    'kawari': 'thay vì',
    'beki': 'nên',
    'mon': 'vì… mà',
    'ni_tsuite': 'về…',
    'mono_ka': 'đời nào…!',
    'kkonai': 'không đời nào',
    'ni_kimatteru': 'chắc chắn là',
}


def definitions():
    return {pid: {'name': n, 'level': lv, 'vi': vi, 'short': SHORT[pid]} for pid, n, lv, vi, _ in PATTERNS}
