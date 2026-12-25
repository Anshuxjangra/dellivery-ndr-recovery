from .state_machine import Payload

LANG = ["en", "hi", "hinglish", "ta"]
TEXT = {
    "unreachable": "We couldn’t reach you for delivery.|डिलीवरी के समय संपर्क नहीं हो पाया।|Delivery ke waqt aapse contact nahi hua.|டெலிவரிக்கு உங்களைத் தொடர்பு கொள்ள முடியவில்லை.",
    "wrong_address": "We couldn’t find your address.|पता नहीं मिला।|Address nahi mila.|முகவரி கிடைக்கவில்லை.",
    "refused": "Delivery was declined. Would you like another attempt or a return?|डिलीवरी मना की गई। दोबारा भेजें या वापस करें?|Delivery refuse hui. Dobara bhejein ya return karein?|டெலிவரி மறுக்கப்பட்டது. மீண்டும் அனுப்பவா அல்லது திருப்பி அனுப்பவா?",
    "not_ordered": "Did you or someone at home order this parcel? If not, you can request a return.|क्या घर में किसी ने यह ऑर्डर किया? नहीं तो वापसी का अनुरोध कर सकते हैं।|Kya ghar mein kisi ne order kiya? Nahi toh return bol sakte hain.|வீட்டில் யாராவது ஆர்டர் செய்தீர்களா? இல்லையெனில் திருப்பி அனுப்பலாம்.",
    "cod": "Cash wasn’t ready. Would you like a prepaid link?|नकद नहीं था। ऑनलाइन भुगतान का लिंक चाहिए?|Cash ready nahi tha. Online payment link chahiye?|பணம் தயாராக இல்லை. ஆன்லைன் கட்டண இணைப்பு வேண்டுமா?",
    "ask_time": "Which time works best — morning, afternoon or evening?|सुबह, दोपहर या शाम में से कौन सा समय ठीक है?|Subah, dopahar ya shaam mein se kaunsa time theek hai?|காலை, மதியம் அல்லது மாலை எது வசதியானது?",
    "ask_day": "Which day? Choose today or one of the next three days, except Sunday.|कौन सा दिन? आज या अगले तीन दिन में से चुनें, रविवार छोड़कर।|Kaunsa din? Aaj ya agle teen din mein se chunein, Sunday chhodkar.|எந்த நாள்? இன்று அல்லது அடுத்த மூன்று நாட்களில் ஞாயிறு தவிர ஒரு நாளைத் தேர்ந்தெடுக்கவும்.",
    "slot": "Which day and time work? Today through the next 3 days, except Sunday. Morning, afternoon or evening.|आज से अगले 3 दिन में रविवार छोड़कर कौन सा दिन और समय ठीक है? सुबह, दोपहर या शाम।|Aaj se agle 3 din tak Sunday chhodkar kaunsa din aur time? Subah, dopahar ya shaam.|இன்று முதல் அடுத்த 3 நாட்களுக்குள் ஞாயிறு தவிர எந்த நாள்? காலை, மதியம் அல்லது மாலை.",
    "ask_pin": "Please send one six-digit delivery PIN.|कृपया एक 6 अंकों का पिनकोड भेजें।|Ek 6 digit delivery PIN bhejiye.|ஒரு 6 இலக்க அஞ்சல் குறியீட்டை அனுப்பவும்.",
    "ask_landmark": "What landmark is nearby? Write “near” followed by its name.|पास में क्या है? नाम के बाद “के पास” लिखें।|Landmark ka naam aur uske baad “ke paas” likhiye.|அருகில் என்ன உள்ளது? பெயருக்குப் பின் “அருகில்” என எழுதவும்.",
    "unserved": "We couldn't verify delivery to that PIN. Please send another six-digit PIN.|इस पिन पर सेवा की पुष्टि नहीं हुई। दूसरा 6 अंकों का पिन भेजें।|Is PIN pe delivery verify nahi hui. Doosra 6 digit PIN bhejiye.|இந்த அஞ்சல் குறியீட்டில் சேவையை உறுதி செய்ய முடியவில்லை. வேறு 6 இலக்க குறியீட்டை அனுப்பவும்.",
    "details": "Please share the house number, street, nearby landmark and six-digit serviceable PIN.|मकान नंबर, सड़क, पास की निशानी और सेवा वाला 6 अंकों का पिन भेजें।|House number, street, landmark aur serviceable 6 digit PIN bhejiye.|வீட்டு எண், தெரு, அருகிலுள்ள அடையாளம் மற்றும் சேவையுள்ள 6 இலக்க அஞ்சல் குறியீட்டை அனுப்பவும்.",
    "invalid": "That date isn’t available.|उस दिन डिलीवरी नहीं हो सकती।|Woh din available nahi hai.|அந்த நாள் கிடைக்கவில்லை.",
    "address": "Update address to|नया पता|Naya address|புதிய முகவரி",
    "reattempt": "Try delivery again on|दोबारा डिलीवरी|Dobara delivery|மீண்டும் டெலிவரி",
    "morning": "morning|सुबह|subah|காலை",
    "afternoon": "afternoon|दोपहर|dopahar|மதியம்",
    "evening": "evening|शाम|shaam|மாலை",
    "payment-mode": "Switch to prepaid and request a payment link|ऑनलाइन भुगतान का लिंक मंगवाएँ|Prepaid payment link mangwayein|ஆன்லைன் கட்டண இணைப்பு கோரவும்",
    "rto": "Return this parcel to sender|पार्सल वापस भेजें|Parcel return karein|பார்சலைத் திருப்பி அனுப்பவும்",
    "confirm": "Confirm? Reply YES or NO.|पुष्टि करें? हाँ या नहीं लिखें।|Confirm karein? Haan ya nahi likhein.|உறுதி செய்கிறீர்களா? ஆம் அல்லது இல்லை என எழுதவும்.",
    "close_politely": "Sorry for the trouble. We’ll stop here.|असुविधा के लिए माफ़ करें। यहीं रुकते हैं।|Sorry, hum yahin rukte hain.|சிரமத்திற்கு மன்னிக்கவும். இங்கே நிறுத்துகிறோம்.",
    "no_promise": "I can’t offer refunds, discounts or free delivery.|मैं रिफंड, छूट या मुफ्त डिलीवरी नहीं दे सकता।|Refund, discount ya free delivery offer nahi kar sakte.|பணம் திரும்ப, தள்ளுபடி அல்லது இலவச டெலிவரி வழங்க முடியாது.",
    "redirect": "I can help with delivery timing, address, prepaid or returns.|डिलीवरी का समय, पता, ऑनलाइन भुगतान या वापसी में मदद कर सकते हैं।|Delivery time, address, prepaid ya return mein help kar sakte hain.|டெலிவரி நேரம், முகவரி, கட்டணம் அல்லது திருப்பி அனுப்ப உதவலாம்.",
    "human": "Our team will review this. No further confirmation needed.|हमारी टीम जाँच करेगी।|Hamari team check karegi.|எங்கள் குழு சரிபார்க்கும்.",
    "clarify_action": "Should we return the parcel or arrange delivery? Please choose one.|पार्सल वापस भेजें या डिलीवरी करवाएँ? एक विकल्प चुनें।|Parcel wapas bhejein ya delivery karvayein? Ek option chuniye.|பார்சலைத் திருப்பி அனுப்பவா அல்லது டெலிவரி செய்யவா? ஒன்றைத் தேர்வு செய்யவும்.",
    "choose": "Please choose one request, a delivery time or a prepaid link?|पहले डिलीवरी का समय तय करें या भुगतान का लिंक मंगवाएँ?|Pehle delivery time ya prepaid link?|முதலில் டெலிவரி நேரமா அல்லது கட்டண இணைப்பா?",
    "done_reattempt": "Your next delivery attempt is scheduled. Thank you.|अगली डिलीवरी का समय दर्ज हो गया। धन्यवाद।|Agli delivery ka slot book ho gaya. Shukriya.|அடுத்த டெலிவரி நேரம் பதிவு செய்யப்பட்டது. நன்றி.",
    "done_address": "Your delivery address has been updated. Thank you.|डिलीवरी का पता बदल दिया गया है। धन्यवाद।|Delivery address update ho gaya. Shukriya.|டெலிவரி முகவரி மாற்றப்பட்டது. நன்றி.",
    "done_payment-mode": "A prepaid link has been requested. This does not confirm payment.|भुगतान लिंक का अनुरोध दर्ज है। भुगतान की पुष्टि अभी नहीं हुई है।|Payment link request ho gaya. Payment abhi confirm nahi hua.|கட்டண இணைப்பு கோரப்பட்டது. பணம் செலுத்தியதாக இன்னும் உறுதியாகவில்லை.",
    "done_rto": "The return request is recorded. Thank you.|वापसी का अनुरोध दर्ज हो गया। धन्यवाद।|Return request darj ho gayi. Shukriya.|திருப்பி அனுப்பும் கோரிக்கை பதிவு செய்யப்பட்டது. நன்றி.",
    "done": "Confirmed in the delivery system. Thank you.|सिस्टम में दर्ज हो गया। धन्यवाद।|System mein confirm ho gaya. Shukriya.|பதிவு செய்யப்பட்டது. நன்றி.",
    "reminder": "Still need help with your parcel?|पार्सल के लिए मदद चाहिए?|Parcel ke liye help chahiye?|பார்சலுக்கு உதவி வேண்டுமா?",
}


def say(k: str, l: str) -> str:
    return TEXT[k].split("|")[LANG.index(l)]


def opener(reason: str, l: str) -> str:
    k = {
        "ADDRESS_ISSUE": "wrong_address",
        "CUSTOMER_REFUSED": "refused",
        "CUSTOMER_NOT_ORDERED": "not_ordered",
        "COD_NOT_READY": "cod",
        "FUTURE_DELIVERY_REQUESTED": "slot",
    }.get(reason, reason.lower())
    if k not in ("wrong_address", "not_ordered", "refused", "slot", "cod"):
        k = "unreachable"
    return say(k, l) + (
        " " + say("details" if k == "wrong_address" else "slot", l)
        if k in ("wrong_address", "unreachable")
        else ""
    )


def proposal(k: str, d: Payload, l: str) -> str:
    s = say(k, l)
    if k == "address":
        s += " " + ", ".join(d[x] for x in ("line1", "landmark", "city", "pincode"))
    if k == "reattempt":
        s += " " + d["date"] + " " + say(d["slot"], l)
    return s + ". " + say("confirm", l)
