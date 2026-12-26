import pytest

from desk.store import is_stop_request


@pytest.mark.parametrize("text", [
    "خلاص صرفت نظر، محدش يتواصل معايا تاني.",
    "وقفوا أي مكالمات أو رسائل ليا.",
    "شيلوني من القايمة لو سمحتوا.",
    "ياريت تلغوا اشتراكي ومتبعتوش حاجة تاني.",
    "امسحوا رقمي من عندكم وبلاش رسايل.",
    "Actually please delete my number and stop texting.",
    "Unsubscribe me from all property alerts, including WhatsApp.",
    "Found something through a friend, don't contact me again.",
    "No more sales calls or messages from your office please, I'm renting instead.",
    "You have the wrong number. Please take me off your contact list.",
    "اشترينا خلاص، unsubscribe me from your list.",
    "Please stop contacting me بخصوص أي شقق، I'm moving abroad.",
    "شيلوا رقمي please، no more calls or texts.",
    "Wrong person يا جماعة، بلاش أي تواصل تاني.",
    "Forget it، امسحوا نمرتي ووقفوا الرسايل.",
    "Remove my phone number please",
    "Please take me off the mailing list.",
    "We've decided to rent instead. Please don't contact us again.",
    "I keep getting your offers بالغلط، شيلوا الرقم ده من عندكم ومتبعتوش تاني",
    "Please take this number off your contact list. We already bought elsewhere.",
    "الرقم ده مش بتاع صاحب الطلب، امسحوه من عندكم ومتتصلوش تاني",
    "معلش wrong number، من فضلكم متبعتوش أي رسائل تاني",
    "بعد إذنك امسح نمرتي",
    "بعد إذنكم بلاش أي مكالمات أو رسايل تاني، الطلب اتلغى.",
    "بعد اذنكم شيلوا رقمي",
    "ماتبعَتوش حاجة تاني",
    "لو سمحتوا بلاش رسايل",
    "شيلوا رقمي",
    "No more calls",
    "Please take my number off the calling list",
    "ممنوع تتواصلوا معايا",
    "بلاش تبعتولي تاني",
    "اشتريت خلاص بلاش تبعتولي تاني",
    "وقفوا كل المكالمات والرسايل",
    "Please stop calling and texting me",
    "Please stop all calls",
    "Actually stop contacting me",
    "I changed my mind and please delete my number",
    "I want to visit but stop contacting me",
    "Please stop sending offers",
    "بلاش أي اتصالات",
    "متبعتوليش تاني",
    "من فضلكم ما تبعتوش تاني.",
    "متبعتوش تاني",
    "ما تتواصلوش معايا",
    'The agent said "call me". Please delete my number.',
])
def test_contact_opt_out(text):
    assert is_stop_request(text)


@pytest.mark.parametrize("text", [
    "Please don't delete my number",
    "Don't stop calling and texting me",
    "Do not take me off your contact list",
    "No more sales offices?",
    "Don't stop sending me offers",
    "Stop sending me offers below 5 million",
    "متبعتوليش تفاصيل الشقة دي",
    "متبعتوش تاني عرض لسه",
    "Delete my viewing request",
    'He wrote "take this number off the list" yesterday',
    "امسحوه من عندكم عشان هبعتلكم ميعاد جديد",
    "مش عايزكم تلغوا اشتراكي",
    "محدش يتواصل معايا ليه؟",
    "بلاش أي مقدم",
    "بعد إذنكم بلاش ميعاد السبت",
    "هو بيسأل «بعد إذنكم بلاش أي مكالمات» معناها إيه؟",
    "امسحوا ميعاد الزيارة",
    'What does "no thanks, unsubscribe me" mean?',
    "هو قال «تمام، وقفوا الرسايل» وأنا لسه مهتم",
    "Is ‘hello, stop texting me’ the example?",
])
def test_unrelated_negated_or_quoted_command(text):
    assert not is_stop_request(text)


def test_legacy_preserves_original_clause_matching():
    assert not is_stop_request("Please delete my number", legacy=True)
    assert is_stop_request("Please stop texting me", legacy=True)
    assert is_stop_request('What does "no thanks, unsubscribe me" mean?', legacy=True)
