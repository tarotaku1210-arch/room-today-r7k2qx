"""Builds ROOM post captions in a fixed four-line form:

    1. 〇〇な人へ。            who it is for / the worry or use case
    2. one sentence on what gets easier, in our own words
    3. 「私なら〜したいです。」   the poster's own-preference line, pre-filled (editable); never claims use or purchase
    4. 3-4 hashtags            words people actually search for

Deliberately NOT in the text (ROOM guidelines): the shop's product name or copy,
price, review counts, claims about the body ("よく眠れる", "冷えが治る"),
requests to click, look-alike brand words.

Wording is composed from pools, seeded by the item code and a `variant` number.
`unique_caption` tries variants until the result differs enough from captions
already used, so posts don't read alike.
"""
from __future__ import annotations

import random
import re
from typing import Iterable, Optional

from .api import Item

CAPTION_FORMAT = 3  # bump when the caption layout changes; saved daily picks are rewritten on a mismatch
DEFAULT_TEMPLATE = "{pain}\n{benefit}\n{voice}\n{hashtags}"
MAX_LENGTH = 300  # keep well under ROOM's comment limit
MAX_NAME_LENGTH = 36
MIN_TAGS, MAX_TAGS = 3, 4

GIFT_WORDS = ("ギフト", "プレゼント", "贈り物", "内祝い", "御祝", "お祝い", "誕生日", "母の日", "父の日", "お歳暮", "お中元")

# --- line 1: who it is for ("〇〇な人へ。"). Stems only; "人へ。" is appended. -------------
# Keys are title keywords. The entry with the most hits wins (ties: first listed).
PAIN_POINTS = [
    (("着る毛布", "着るブランケット"), [
        "ブランケットがずり落ちてくるのが嫌な", "ソファで毛布を何度もかけ直している", "在宅ワーク中、足元や肩まわりが冷える",
        "車の中や待ち時間に、羽織れるものがほしい", "座ったまま、手も使いたい", "毛布をかけると、動きにくいのが気になる",
        "お風呂上がりのひとときも、あったかく過ごしたい", "ふだんの部屋着にも使えるものを探している"]),
    (("ブランケット", "ひざ掛け", "ひざかけ"), [
        "デスクでひざまわりが冷える", "ソファでくつろぐとき、さっとかけられるものがほしい", "オフィスや車で使える、ちょうどいいサイズを探している",
        "冷房や暖房の効き具合で、体感温度が変わるのが気になる", "リビングに置いても素敵に見えるものがほしい"]),
    (("加湿器", "加湿"), [
        "暖房で部屋がカラカラになるのが気になる", "夜の寝室の乾燥が気になる", "デスクまわりの乾燥が気になる",
        "冬の乾燥で、のどの乾きが気になる", "静電気や肌のつっぱりが気になる季節を迎える", "加湿器を置きたいけれど、場所に困っている",
        "朝起きたとき、部屋の乾いた空気が気になる", "お手入れが簡単な加湿器を探している"]),
    (("空気清浄", "清浄機"), [
        "花粉やほこりが気になる季節を迎える", "部屋干しのにおいが気になる", "ペットや料理のにおいが気になる",
        "窓を開けにくい時期の空気が気になる", "リビングの空気を整えたい", "来客の前に、部屋の空気を整えたい"]),
    (("掃除", "クリーナー", "モップ", "ワイパー"), [
        "掃除に時間をかけたくない", "しゃがんでの床掃除が億劫", "気づくと溜まってしまう汚れが気になる",
        "忙しくても、さっときれいにしたい", "掃除道具の出し入れが面倒", "すき間の汚れまで手が届かないのが悩み"]),
    (("収納", "ラック", "ボックス", "整理"), [
        "すぐ散らかってしまう場所に悩んでいる", "狭い部屋で収納が足りない", "探し物に毎朝バタバタしている",
        "見た目もすっきり片付けたい", "子どものおもちゃの置き場に困っている", "デッドスペースを活かしたい"]),
    (("枕", "布団", "毛布", "シーツ", "パジャマ"), [
        "寝具を新しくしたいけれど、選びきれない", "朝晩の寒さで、布団から出るのがつらい", "寝室を居心地よく整えたい",
        "肌ざわりのいい寝具がほしい", "季節の変わり目に、寝具を見直したい", "毎日使うものだから、質にこだわりたい"]),
    (("コーヒー", "紅茶", "お茶", "ティー"), [
        "おうち時間をもう少し楽しみたい", "仕事の合間に、ほっとできる時間がほしい", "朝の一杯を、ちょっと特別にしたい",
        "お気に入りの味を探している", "いつもの休憩を、少しだけ変えてみたい"]),
    (("マグ", "カップ", "ティーカップ", "グラス"), [
        "毎日使うものだから、お気に入りを選びたい", "お客さまに出せる器を探している", "おうち時間の飲み物を、もっと楽しみたい",
        "食卓やデスクまわりの雰囲気を変えたい"]),
    (("キッチン", "フライパン", "鍋", "包丁", "調理"), [
        "毎日のごはん作りを、少しラクにしたい", "調理の手間や洗い物が気になる", "忙しい日でも、手早く支度したい",
        "キッチンまわりを使いやすくしたい", "料理の道具を買い替えようか迷っている"]),
    (("バッグ", "リュック", "財布", "ポーチ"), [
        "荷物が多くて、バッグの中が散らかりやすい", "毎日使える、ちょうどいいサイズを探している",
        "おしゃれと使いやすさを両立したい", "小物がすぐ行方不明になる", "通勤にも休日にも使えるものがほしい"]),
    (("スキンケア", "化粧", "美容", "クリーム", "パック", "ヘアケア", "シャンプー"), [
        "毎日のお手入れを、もう少し丁寧にしたい", "忙しくて自分のケアが後回しになりがち", "お風呂上がりの時間を大切にしたい",
        "新しいケア用品を試したいけれど、迷っている", "ご褒美になるアイテムを探している"]),
    (("ペット", "犬", "猫"), [
        "大切な家族が快適に過ごせるものを探している", "お留守番の時間が気になる", "毎日のお世話をラクにしたい",
        "ペットの居場所を居心地よくしたい", "お散歩やおでかけの準備を手早くしたい"]),
    (("あったか", "暖", "ヒーター", "ホットカーペット"), [
        "足元の冷えが気になる", "朝晩の寒さがつらい", "電気代を気にしつつ、あたたかく過ごしたい",
        "在宅ワークで体が冷えやすい", "冬のおうち時間を、もっと快適にしたい", "寒い脱衣所での時間が憂うつ"]),
]
EVENT_PAINS = [
    "イベントの準備を、早めに済ませたい", "毎年の行事を、ちょっと特別に過ごしたい", "準備に追われる時期、手軽にそろえたい",
    "家族や友人と、季節の行事を楽しみたい", "行事の前に、バタバタしたくない",
]
EVENT_BENEFITS = [
    "準備の手間が減ると、当日を楽しむ余裕が生まれます。",
    "季節の行事を、気軽に楽しみやすくなります。",
    "早めにそろえておくと、直前に慌てずに済みそうです。",
]
GIFT_PAINS = [
    "贈り物選びに迷っている", "ちょっとしたお礼や内祝いを探している", "相手に気をつかわせない贈り物を選びたい",
    "お世話になった人に、気持ちを伝えたい", "季節のごあいさつに、何を贈ろうか考えている",
]
GIFT_BENEFITS = [
    "贈り物にしやすい雰囲気なので、渡す場面を思い浮かべながら選べます。",
    "包みや見た目が整っているタイプなら、そのまま手渡しやすそうです。",
    "相手の好みに合わせて選べると、贈る時間も楽しくなります。",
]
GENERIC_PAINS = [
    "毎日の「ちょっと面倒」を減らしたい", "忙しくても、暮らしを少し整えたい", "ずっと気になっていたけど、選べずにいる",
    "家事や支度の時間を短くしたい", "お気に入りのものに囲まれて暮らしたい", "買って後悔したくない、慎重派の",
    "自分へのご褒美を探している", "暮らしの小さな不便を、ひとつ解消したい",
]
# Title feature word -> a worry/use case it speaks to (used when no category matched or to add variety)
FEATURE_PAINS = {
    "静音": "動作音が気になって、夜に使いにくい", "大容量": "こまめな補充や交換が面倒", "コンパクト": "置き場所に困っている",
    "卓上": "デスク周りで使えるものを探している", "コードレス": "コードが邪魔になるのがイヤ", "充電式": "コンセントの場所を気にせず使いたい",
    "折りたたみ": "しまう場所が少ない", "ギフト": "贈り物選びに迷っている", "まとめ買い": "買い足す手間を減らしたい",
    "防水": "水まわりでも気兼ねなく使いたい", "軽量": "持ち運びや片付けをラクにしたい", "速乾": "洗濯物の乾きにくさが悩み",
    "丸洗い": "お手入れの手間が気になる", "省エネ": "電気代が気になる", "日本製": "品質にこだわりたい",
}

# --- line 2: what gets easier, one sentence. Hedged where the product may vary. ------------
BENEFITS = [
    (("着る毛布", "着るブランケット"), [
        "着る毛布なら、ソファでも車の中でも、くるまったまま動けます。",
        "羽織って使えるので、かけ直す手間が減りそうです。",
        "手を出せるタイプなら、スマホや読書もしながら過ごせます。",
        "肩から包めるので、座りっぱなしの時間も使いやすそうです。",
        "ひざ掛けより動きやすいので、家の中の移動もラクになります。"]),
    (("ブランケット", "ひざ掛け", "ひざかけ"), [
        "さっとかけられるので、ちょっと冷える場面でも使いやすそうです。",
        "ひざ掛けとして使えば、デスクでもソファでも気軽に使えます。",
        "持ち運びしやすいサイズなら、車や外出先にも連れていけそうです。",
        "インテリアになじむ色なら、出しっぱなしでも部屋の雰囲気を邪魔しません。"]),
    (("加湿器", "加湿"), [
        "置くだけで、乾きやすい部屋の空気をうるおいやすくなります。",
        "寝室やデスクに置けば、空気の乾きが気になる場所のケアがラクになります。",
        "水を入れてスイッチを入れるだけなので、毎日の習慣にしやすそうです。",
        "場所を選ばず置けると、冬の乾燥対策がぐっとラクになります。",
        "お手入れしやすい形なら、使い続けるハードルも下がりそうです。"]),
    (("空気清浄", "清浄機"), [
        "リビングに置いておけば、空気の気になる時期の安心感が増します。",
        "部屋干しや調理のあとも、空気を入れ替えやすくなりそうです。",
        "つけっぱなしにしやすいタイプなら、掃除の手間も減らせそうです。"]),
    (("掃除", "クリーナー", "モップ", "ワイパー"), [
        "さっと取り出して使えるので、掃除のハードルが下がります。",
        "気になったときにすぐ動けるので、汚れを溜めにくくなります。",
        "軽く扱えるタイプなら、毎日の掃除がラクになりそうです。",
        "広い面もすき間も、手早く済ませやすくなります。"]),
    (("収納", "ラック", "ボックス", "整理"), [
        "ものの定位置が決まると、探す時間がぐっと減ります。",
        "縦の空間を使えるので、床まわりがすっきりしやすくなります。",
        "見た目をそろえて片付けられるので、部屋が整って見えます。",
        "出し入れしやすい形なら、片付けが続けやすくなります。"]),
    (("枕", "布団", "毛布", "シーツ", "パジャマ"), [
        "肌ざわりのいいものに替えるだけで、寝室の居心地が変わります。",
        "毎日触れるものだから、手に取る瞬間がちょっと楽しみになります。",
        "季節に合わせて見直すと、寝る前の時間がもっと心地よくなりそうです。"]),
    (("コーヒー", "紅茶", "お茶", "ティー"), [
        "お気に入りがあると、ひと休みの時間が楽しみになります。",
        "選ぶ楽しさもあるので、気分に合わせて味わえます。",
        "いつもの休憩が、ちょっとした楽しみの時間になりそうです。"]),
    (("マグ", "カップ", "ティーカップ", "グラス"), [
        "手に取るたびに気分が上がるので、毎日の一杯が特別になります。",
        "お気に入りの器があると、ひと休みの時間が楽しみになります。",
        "見た目がそろうと、テーブルまわりの雰囲気も整います。"]),
    (("キッチン", "フライパン", "鍋", "包丁", "調理"), [
        "使いやすい道具があると、毎日の調理が少しラクになります。",
        "手早く支度できると、ごはんの時間の余裕が生まれます。",
        "洗い物や片付けの手間も減らせそうです。"]),
    (("バッグ", "リュック", "財布", "ポーチ"), [
        "中身が整理できると、出かける前のバタバタが減ります。",
        "ちょうどいいサイズだと、毎日の荷物が軽く感じられます。",
        "シーンを選ばず使えると、持ち替えの手間も減ります。"]),
    (("スキンケア", "化粧", "美容", "クリーム", "パック", "ヘアケア", "シャンプー"), [
        "お手入れの時間が、ちょっとしたご褒美になります。",
        "続けやすい使い心地だと、毎日のケアが習慣にしやすくなります。",
        "選ぶ楽しさもあるので、自分に合うものを探す時間も楽しめます。"]),
    (("ペット", "犬", "猫"), [
        "お世話の手間が減ると、触れ合う時間が増やせます。",
        "居心地のいい場所があると、おうちでの時間がもっと楽しくなります。",
        "準備がラクになると、おでかけも気軽になります。"]),
    (("あったか", "暖", "ヒーター", "ホットカーペット"), [
        "足元からあたたかくしやすいので、寒い日の動き出しがラクになります。",
        "冬のおうち時間を、快適に過ごしやすくなります。",
        "使いたいときにすぐ使えると、寒さを我慢せずに済みます。"]),
]
GENERIC_BENEFITS = [
    "毎日の小さな手間を、ひとつ減らしてくれそうです。", "暮らしの中の「ちょっと不便」が、ラクになりそうです。",
    "取り入れるだけで、日々の時間に少し余裕が生まれそうです。", "使い始めると、手放せなくなりそうな一品です。",
    "選ぶ時間も含めて、暮らしを整える楽しみが増えそうです。", "いつもの暮らしに、さりげなくなじみそうです。",
]
FEATURE_BENEFITS = {
    "静音": "動作音が控えめなタイプなので、夜や在宅ワーク中も使いやすそうです。",
    "大容量": "容量が大きめなので、補充や交換の回数を減らしやすそうです。",
    "コンパクト": "コンパクトなので、置き場所を選びにくそうです。",
    "卓上": "卓上サイズなので、デスクまわりでも使いやすそうです。",
    "コードレス": "コードレスなので、使う場所を選びにくそうです。",
    "充電式": "充電式なので、コンセントの位置を気にせず使いやすそうです。",
    "折りたたみ": "折りたためるので、使わないときの収納がラクそうです。",
    "軽量": "軽めなので、持ち運びや片付けがラクそうです。",
    "防水": "水まわりでも使いやすい仕様なので、気兼ねなく使えそうです。",
    "速乾": "乾きやすいタイプなので、洗濯のあとの手間が減らせそうです。",
    "丸洗い": "丸洗いできるタイプなので、お手入れがラクそうです。",
    "省エネ": "省エネタイプなので、電気代が気になる季節も安心して使えそうです。",
    "ギフト": "贈り物にしやすい雰囲気なので、選ぶ時間も楽しくなりそうです。",
    "日本製": "日本製を選びたい人には、安心材料のひとつになりそうです。",
}

# --- line 3: the poster's own preference, pre-filled. Always "私なら〜たいです。" so it never claims
# that the product was bought or used. Gift items say who they would give it to. -----------------
VOICES = [
    (("着る毛布", "着るブランケット"), ["私なら、在宅ワークの足元の冷え対策に使いたいです。", "私なら、ソファでのんびりする時間に着たいです。",
                                  "私なら、冬の夜の読書タイムに使いたいです。"]),
    (("ブランケット", "ひざ掛け", "ひざかけ"), ["私なら、デスクのひざ掛けとして使いたいです。", "私なら、ソファの定位置に置いておきたいです。",
                                      "私なら、車の中に1枚置いておきたいです。"]),
    (("加湿器", "加湿"), ["私なら、寝室に置いて使いたいです。", "私なら、デスクの近くに置きたいです。", "私なら、リビングで使いたいです。"]),
    (("空気清浄", "清浄機"), ["私なら、リビングに置いて使いたいです。", "私なら、寝室に置きたいです。", "私なら、部屋干しをする部屋で使いたいです。"]),
    (("掃除", "クリーナー", "モップ", "ワイパー"), ["私なら、週末の掃除に取り入れたいです。", "私なら、気づいたときにさっと使いたいです。",
                                         "私なら、年末の大掃除にそろえたいです。"]),
    (("収納", "ラック", "ボックス", "整理"), ["私なら、散らかりやすい場所から整えたいです。", "私なら、クローゼットまわりで使いたいです。",
                                      "私なら、洗面所やキッチンで使いたいです。"]),
    (("枕", "布団", "毛布", "シーツ", "パジャマ"), ["私なら、寝室を整えるときに選びたいです。", "私なら、冬の寝具の見直しに使いたいです。",
                                          "私なら、自分へのご褒美に選びたいです。"]),
    (("コーヒー", "紅茶", "お茶", "ティー"), ["私なら、仕事の合間の休憩に楽しみたいです。", "私なら、休日の朝にゆっくり味わいたいです。",
                                      "私なら、おうちカフェの時間に楽しみたいです。"]),
    (("マグ", "カップ", "ティーカップ", "グラス"), ["私なら、毎日のお茶の時間に使いたいです。", "私なら、デスクのお供にしたいです。",
                                            "私なら、来客用にも使いたいです。"]),
    (("キッチン", "フライパン", "鍋", "包丁", "調理"), ["私なら、毎日のごはん作りに取り入れたいです。", "私なら、忙しい平日の夕食に使いたいです。",
                                              "私なら、週末の作り置きに使いたいです。"]),
    (("バッグ", "リュック", "財布", "ポーチ"), ["私なら、通勤やお出かけに使いたいです。", "私なら、休日のお出かけ用に選びたいです。",
                                      "私なら、旅行や外出先で使いたいです。"]),
    (("スキンケア", "化粧", "美容", "クリーム", "パック", "ヘアケア", "シャンプー"), ["私なら、お風呂上がりの時間に使いたいです。",
                                                              "私なら、自分へのご褒美に選びたいです。", "私なら、夜のケアの時間に取り入れたいです。"]),
    (("ペット", "犬", "猫"), ["私なら、お留守番のときに使いたいです。", "私なら、毎日のお世話に取り入れたいです。", "私なら、おでかけの準備に使いたいです。"]),
    (("あったか", "暖", "ヒーター", "ホットカーペット"), ["私なら、足元の寒い場所に置きたいです。", "私なら、在宅ワークのデスクまわりで使いたいです。",
                                               "私なら、冬の朝のリビングで使いたいです。"]),
]
GENERIC_VOICES = ["私なら、毎日の暮らしの中で使いたいです。", "私なら、おうち時間に取り入れたいです。", "私なら、まずひとつ試してみたいです。"]
EVENT_VOICES = ["私なら、家族で楽しむ時間に取り入れたいです。", "私なら、早めにそろえて当日を楽しみたいです。", "私なら、友人との集まりに使いたいです。"]
GIFT_VOICES = ["私なら、お世話になった人に贈りたいです。", "私なら、仲のいい友人に贈りたいです。", "私なら、家族に贈りたいです。",
               "私なら、同僚へのお礼に贈りたいです。"]

# --- hashtags: words people search for (3-4 per post) -------------------------------------------
CATEGORY_TAGS = [
    (("おせち", "福袋", "クリスマス", "ハロウィン", "お歳暮", "お中元", "母の日", "父の日", "バレンタイン", "ひな祭り", "お正月", "年末年始"), ["季節のイベント", "イベント準備", "おうち時間", "暮らしを楽しむ"]),
    (("着る毛布", "着るブランケット"), ["着る毛布", "部屋着", "冬のおうち時間", "あったかグッズ", "在宅ワーク"]),
    (("ブランケット", "ひざ掛け", "ひざかけ"), ["ブランケット", "ひざ掛け", "冬のおうち時間", "あったかグッズ"]),
    (("加湿器", "加湿"), ["加湿器", "乾燥対策", "冬支度", "おすすめ家電", "在宅ワーク"]),
    (("空気清浄", "清浄機"), ["空気清浄機", "花粉対策", "おすすめ家電", "部屋干し"]),
    (("掃除", "クリーナー", "モップ", "ワイパー"), ["掃除グッズ", "時短家事", "大掃除", "お掃除"]),
    (("収納", "ラック", "ボックス", "整理"), ["収納アイデア", "片付け", "整理整頓", "すっきり暮らす"]),
    (("枕", "布団", "毛布", "シーツ", "パジャマ"), ["寝具", "寝室インテリア", "冬支度", "ふわふわ"]),
    (("コーヒー", "紅茶", "お茶", "ティー", "マグ", "カップ", "グラス"), ["おうちカフェ", "カフェタイム", "お茶時間", "キッチン雑貨"]),
    (("キッチン", "フライパン", "鍋", "包丁", "調理"), ["キッチン用品", "時短料理", "キッチン雑貨", "料理好きと繋がりたい"]),
    (("バッグ", "リュック", "財布", "ポーチ"), ["バッグ", "お出かけ", "プチプラ", "大人コーデ"]),
    (("スキンケア", "化粧", "美容", "クリーム", "パック", "ヘアケア", "シャンプー"), ["スキンケア", "美容好きさんと繋がりたい", "自分磨き", "ご褒美"]),
    (("ペット", "犬", "猫"), ["ペットグッズ", "愛犬", "愛猫", "犬のいる暮らし"]),
    (("あったか", "暖", "ヒーター", "ホットカーペット"), ["防寒グッズ", "冬支度", "寒さ対策", "あったかグッズ"]),
]
GENERIC_TAGS = ["おすすめ", "暮らしを楽しむ", "楽天市場", "日用品"]

FEATURE_WORDS = [
    "大容量", "静音", "軽量", "コンパクト", "卓上", "充電式", "コードレス", "防水", "ギフト",
    "日本製", "国産", "無添加", "まとめ買い", "おしゃれ", "ふわふわ", "ワイヤレス",
    "抗菌", "速乾", "丸洗い", "折りたたみ", "薄型", "省エネ",
]

# --- product-name cleanup (custom templates only; the default form never shows the name) ----------
_PROMO_WORDS = ("クーポン", "OFF", "off", "オフ", "ポイント", "P\\d+倍", "倍", "送料", "楽天", "1位", "位", "限定", "セール",
                "SALE", "sale", "特価", "最安", "円", "お買い物マラソン", "スーパー", "SS", "半額", "割引", "まで", "対象",
                "期間", "レビュー", "あす楽", "即納", "在庫", "今だけ", "本日", "メール便", "ランキング", "受賞", "プレゼント")
_BRACKETS = [("【", "】"), ("［", "］"), ("[", "]"), ("＼", "／"), ("★", "★"), ("☆", "☆"), ("◆", "◆"),
             ("■", "■"), ("「", "」"), ("『", "』"), ("(", ")"), ("（", "）"), ("〈", "〉"), ("《", "》")]
_PROMO_RE = re.compile("|".join(_PROMO_WORDS))


def clean_name(name: str, limit: int = MAX_NAME_LENGTH) -> str:
    """Product title without shop promo text, cut at a natural break (no '…')."""
    text = " ".join(name.replace("　", " ").split())
    for left, right in _BRACKETS:
        pattern = re.escape(left) + (r"[^%s]*" % re.escape(right)) + re.escape(right)
        text = re.sub(pattern, lambda m: " " if _PROMO_RE.search(m.group(0)) else m.group(0), text)
    text = re.sub(r"[＼★☆◆■][^ ]*(?:%s)[^ ]*" % "|".join(_PROMO_WORDS), " ", text)
    text = " ".join(text.strip(" /／＼★☆◆■-").split()) or " ".join(name.split())
    if len(text) <= limit:
        return text
    cut = text.rfind(" ", 12, limit + 1)
    return text[:cut] if cut != -1 else text[:limit]


# --- composing ---------------------------------------------------------------------------------
def _best_match(item: Item, table: list) -> Optional[list]:
    """Entry of `table` whose keywords appear most often in the title (ties: first listed)."""
    best, best_hits = None, 0
    for words, value in table:
        hits = sum(1 for w in words if w in item.name)
        if hits > best_hits:
            best, best_hits = value, hits
    return best


EVENT_WORDS = ("おせち", "福袋", "クリスマス", "ハロウィン", "お歳暮", "お中元", "母の日", "父の日", "バレンタイン", "ひな祭り", "お正月", "年末年始")


def is_event(item: Item) -> bool:
    return any(w in item.name for w in EVENT_WORDS)


def is_gift(item: Item) -> bool:
    return any(w in item.name for w in GIFT_WORDS)


def _pick_pain(item: Item, rng: random.Random) -> str:
    """Line 1: '〇〇な人へ。' from the product's category or title features; generic only as a last resort."""
    pools = []
    if is_gift(item):
        pools += [GIFT_PAINS] * 3  # a gift item speaks to the giver first
    if is_event(item):
        pools += [EVENT_PAINS] * 2
    category = _best_match(item, PAIN_POINTS)
    if category:
        pools += [category] * (1 if is_gift(item) else 3)
    features = [FEATURE_PAINS[w] for w in FEATURE_PAINS if w in item.name]
    if features:
        pools.append(features)
    if not pools:
        pools.append(GENERIC_PAINS)
    stem = rng.choice(rng.choice(pools))
    return f"{stem}人へ。"


def _pick_benefit(item: Item, rng: random.Random) -> str:
    """Line 2: one sentence on what gets easier, never the shop's own words."""
    if is_gift(item) and rng.random() < 0.5:
        return rng.choice(GIFT_BENEFITS)
    if is_event(item) and not _best_match(item, BENEFITS):
        return rng.choice(EVENT_BENEFITS)
    features = [FEATURE_BENEFITS[w] for w in FEATURE_BENEFITS if w in item.name and w != "ギフト"]
    category = _best_match(item, BENEFITS)
    if features and (not category or rng.random() < 0.4):
        return rng.choice(features)
    return rng.choice(category or GENERIC_BENEFITS)


def _pick_voice(item: Item, rng: random.Random) -> str:
    """Line 3: 'what I would do' in the poster's voice; a preference, not a claim of having used it."""
    if is_gift(item):
        return rng.choice(GIFT_VOICES)
    category = _best_match(item, VOICES)
    if category:
        return rng.choice(category)
    return rng.choice(EVENT_VOICES if is_event(item) else GENERIC_VOICES)


def suggest_hashtags(item: Item, base: Optional[list[str]] = None, *, limit: int = MAX_TAGS,
                     rng: Optional[random.Random] = None) -> list[str]:
    """Your own tags first (up to 2), then category tags, title features, generic tags."""
    rng = rng or random.Random(item.code)
    own = [t.lstrip("#").strip() for t in (base or []) if t.strip("# ")]
    category = list(_best_match(item, CATEGORY_TAGS) or [])
    rest = category[1:]  # the first tag is the main keyword: always kept, the others rotate
    rng.shuffle(rest)
    category = category[:1] + rest
    features = [w for w in FEATURE_WORDS if w in item.name]
    generic = GENERIC_TAGS[:]
    rng.shuffle(generic)
    tags: list[str] = []
    for t in own[:2] + category + features + generic + own[2:]:
        if t and t not in tags:
            tags.append(t)
    return tags[:limit]


def _format_tags(hashtags: Optional[list[str]]) -> str:
    return " ".join(f"#{t.lstrip('#')}" for t in (hashtags or []) if t.strip("# "))


def _cap(text: str) -> str:
    return text if len(text) <= MAX_LENGTH else text[: MAX_LENGTH - 1] + "…"


def compose_caption(item: Item, *, hashtags: Optional[list[str]] = None, variant: int = 0,
                    auto_tags: bool = True) -> str:
    rng = random.Random(f"{item.code}:{variant}")
    tag_list = suggest_hashtags(item, hashtags, rng=rng) if auto_tags else (hashtags or [])
    lines = [_pick_pain(item, rng), _pick_benefit(item, rng), _pick_voice(item, rng), _format_tags(tag_list)]
    return _cap("\n".join(ln for ln in lines if ln))


def build_caption(
    item: Item,
    *,
    template: str = DEFAULT_TEMPLATE,
    hashtags: Optional[list[str]] = None,
    variant: int = 0,
    auto_tags: bool = True,
) -> str:
    """Default template => the four-line form. A custom template may use {pain} {benefit}
    {voice} {hashtags} plus {name} {price} {review} {shop} (its content is the user's own call)."""
    if template == DEFAULT_TEMPLATE:
        return compose_caption(item, hashtags=hashtags, variant=variant, auto_tags=auto_tags)
    rng = random.Random(f"{item.code}:{variant}")
    price = f"{item.price:,}円" if item.price is not None else ""
    review = (f"（レビュー {item.review_average:.1f} / {item.review_count}件）"
              if item.review_average is not None and item.review_count else "")
    tag_list = suggest_hashtags(item, hashtags, rng=rng) if auto_tags else (hashtags or [])
    text = template.format(
        pain=_pick_pain(item, rng), benefit=_pick_benefit(item, rng),
        voice=_pick_voice(item, rng),
        name=clean_name(item.name), price=price, review=review, shop=item.shop,
        hashtags=_format_tags(tag_list),
    )
    return _cap("\n".join(line.rstrip() for line in text.splitlines()).strip())


# --- sale line: one short sentence put before line 1 while a Rakuten sale is on ------------------
# No numbers, point rates or prices: only "buy it while the sale is on". {sale} is the sale's short name.
SALE_GENRES = [
    (("着る毛布", "着るブランケット"), "着る毛布"), (("ブランケット", "ひざ掛け", "ひざかけ"), "ブランケット"),
    (("加湿器", "加湿"), "加湿器"), (("空気清浄", "清浄機"), "空気清浄機"),
    (("掃除", "クリーナー", "モップ", "ワイパー"), "掃除グッズ"), (("収納", "ラック", "ボックス", "整理"), "収納アイテム"),
    (("枕", "布団", "毛布", "シーツ", "パジャマ"), "寝具"), (("コーヒー", "紅茶", "お茶", "ティー"), "お茶の時間のアイテム"),
    (("マグ", "カップ", "ティーカップ", "グラス"), "お気に入りの器"), (("キッチン", "フライパン", "鍋", "包丁", "調理"), "キッチン用品"),
    (("バッグ", "リュック", "財布", "ポーチ"), "バッグや小物"),
    (("スキンケア", "化粧", "美容", "クリーム", "パック", "ヘアケア", "シャンプー"), "美容アイテム"),
    (("ペット", "犬", "猫"), "ペットグッズ"), (("あったか", "暖", "ヒーター", "ホットカーペット"), "防寒グッズ"),
]
SALE_TEMPLATES = [
    "{sale}のうちに買っておきたい{genre}", "{sale}にそろえておきたい{genre}", "{sale}のタイミングで選びたい{genre}",
    "{sale}の買い物リストに入れておきたい{genre}", "{sale}をきっかけに見直したい{genre}", "{sale}で選ぶならこれ",
]
SALE_TEMPLATES_BEFORE = [      # the day before the start: it has not begun yet
    "{sale}の前に見ておきたい{genre}", "{sale}に向けてそろえておきたい{genre}",
    "{sale}が始まる前に選んでおきたい{genre}", "{sale}の買い物リストに先に入れておきたい{genre}",
    "{sale}の前に、気になる{genre}をチェック",
]
_SALE_BANNED = re.compile(r"[0-9０-９]|倍|%|％|円|ポイント|ポイ活|割|半額|特価|OFF|off|クーポン|最安|激安|格安|安い|お得")


def sale_label(label: str) -> str:
    """The sale's short name for the sentence; one that carries numbers, rates or prices becomes 'セール'."""
    label = " ".join((label or "").split())
    return "セール" if not label or _SALE_BANNED.search(label) else label


def sale_line(item: Item, label: str, *, variant: int = 0, before_start: bool = False) -> str:
    """One sentence for the top of the caption. `before_start` is for the day before the sale begins."""
    rng = random.Random(f"sale:{item.code}:{variant}:{before_start}")
    genre = "贈り物" if is_gift(item) else (_best_match(item, SALE_GENRES) or "アイテム")
    templates = SALE_TEMPLATES_BEFORE if before_start else SALE_TEMPLATES
    return rng.choice(templates).format(sale=sale_label(label), genre=genre)


# --- no-repeat guard ----------------------------------------------------------------------------
def _bigrams(text: str) -> set:
    body = "".join(ln for ln in text.splitlines() if not ln.lstrip().startswith("#"))
    body = re.sub(r"\s+", "", body)
    return {body[i:i + 2] for i in range(len(body) - 1)}


def similarity(a: str, b: str) -> float:
    """Jaccard similarity of character bigrams (hashtag lines ignored); 1.0 = identical."""
    x, y = _bigrams(a), _bigrams(b)
    return len(x & y) / len(x | y) if x and y else 0.0


def _body(caption: str) -> list[str]:
    lines = caption.splitlines()
    return lines[1:] if len(lines) >= 5 else lines          # drop a sale line, if one was added on top


def first_line(caption: str) -> str:
    """The '〇〇な人へ。' line, used to avoid repeating the same opening."""
    body = _body(caption)
    return body[0].strip() if body else ""


def unique_caption(
    item: Item,
    *,
    used: Iterable[str],
    template: str = DEFAULT_TEMPLATE,
    hashtags: Optional[list[str]] = None,
    threshold: float = 0.45,
    max_tries: int = 80,
    auto_tags: bool = True,
) -> str:
    """Tries variants until the caption is not too similar to any in `used`."""
    used = list(used)
    used_openings = {first_line(u) for u in used}
    used_benefits = {_body(u)[1].strip() for u in used if len(_body(u)) > 1}
    best, best_score = "", 4.0
    for variant in range(max_tries):
        caption = build_caption(item, template=template, hashtags=hashtags, variant=variant,
                                auto_tags=auto_tags)
        score = max((similarity(caption, u) for u in used), default=0.0)
        lines = _body(caption)
        if first_line(caption) in used_openings:
            score += 1.0  # same opening line as an earlier post: only as a last resort
        if len(lines) > 1 and lines[1].strip() in used_benefits:
            score += 0.5
        if score < threshold:
            return caption
        if score < best_score:
            best, best_score = caption, score
    return best
