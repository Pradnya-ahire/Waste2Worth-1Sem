/* English / Hindi / Marathi label switcher (same approach as the Figma prototype). */
(function () {
  "use strict";
  const T = {
    hi: {
      "How it works": "यह कैसे काम करता है", "Scrap rates": "कबाड़ की दरें", "Log in": "लॉग इन", "Get started": "शुरू करें",
      "Pune’s smarter scrap network": "पुणे का स्मार्ट कबाड़ नेटवर्क", "Schedule a pickup": "पिकअप तय करें", "Explore demo": "डेमो देखें",
      "Verified collectors": "सत्यापित कलेक्टर", "Fair daily rates": "उचित दैनिक दरें", "Digital tracking": "डिजिटल ट्रैकिंग",
      "This month’s impact": "इस महीने का प्रभाव", "Pickup confirmed": "पिकअप की पुष्टि हुई", "Simple & transparent": "सरल और पारदर्शी",
      "From doorstep to new purpose": "घर से नए उपयोग तक", "Request pickup": "पिकअप अनुरोध", "We collect": "हम संग्रह करते हैं",
      "Waste gets a new life": "कचरे को नया जीवन", "Today’s buying rates": "आज की खरीद दरें", "Know what your scrap is worth": "अपने कबाड़ का मूल्य जानें",
      "See all material rates": "सभी सामग्री दरें देखें", "Back to home": "होम पर वापस", "Welcome back": "वापसी पर स्वागत है",
      "Join the network": "नेटवर्क से जुड़ें", "Log in to Waste2Worth": "Waste2Worth में लॉग इन करें", "Create your account": "अपना खाता बनाएं",
      "Customer": "ग्राहक", "Collector": "कलेक्टर", "Hub Manager": "हब प्रबंधक", "Admin": "एडमिन", "Email address": "ईमेल पता", "Password": "पासवर्ड",
      "Remember me": "मुझे याद रखें", "Create an account": "खाता बनाएं", "Full name": "पूरा नाम", "Phone number": "फोन नंबर", "Address": "पता",
      "City": "शहर", "Pin code": "पिन कोड", "Vehicle number": "वाहन नंबर", "Select hub": "हब चुनें", "Create account": "खाता बनाएं",
      "Dashboard": "डैशबोर्ड", "Market rates": "बाजार दरें", "New request": "नया अनुरोध", "My requests": "मेरे अनुरोध",
      "Assigned pickups": "सौंपे गए पिकअप", "History": "इतिहास", "Requests": "अनुरोध", "Collectors": "कलेक्टर", "Assignments": "असाइनमेंट",
      "Verify & complete": "सत्यापित और पूर्ण करें", "Inventory": "इन्वेंटरी", "Hub requests": "हब अनुरोध", "Users": "उपयोगकर्ता",
      "Materials & rates": "सामग्री और दरें", "All requests": "सभी अनुरोध", "Log out": "लॉग आउट", "REQUESTED": "अनुरोधित", "APPROVED": "स्वीकृत",
      "REJECTED": "अस्वीकृत", "ON THE WAY": "रास्ते में", "COLLECTED": "एकत्रित", "SUBMITTED TO HUB": "हब में जमा", "COMPLETED": "पूर्ण",
      "PENDING": "लंबित", "AVAILABLE": "उपलब्ध", "UNAVAILABLE": "अनुपलब्ध", "ACTIVE": "सक्रिय", "Request": "अनुरोध", "Material": "सामग्री",
      "Hub": "हब", "Pickup": "पिकअप", "Status": "स्थिति", "Action": "कार्रवाई", "Active requests": "सक्रिय अनुरोध", "Total recycled": "कुल पुनर्चक्रित",
      "Total earned": "कुल कमाई", "Recent requests": "हाल के अनुरोध", "View all": "सभी देखें", "View": "देखें", "Sell": "बेचें", "Donate": "दान करें",
      "Continue": "आगे बढ़ें", "Back": "वापस", "Confirm request": "अनुरोध की पुष्टि करें", "Cancel": "रद्द करें", "Approve": "स्वीकृत करें",
      "Reject": "अस्वीकार करें", "Newspaper": "अखबार", "Cardboard": "गत्ता", "Plastic": "प्लास्टिक", "Iron": "लोहा", "Aluminium": "एल्युमिनियम"
    },
    mr: {
      "How it works": "हे कसे कार्य करते", "Scrap rates": "भंगार दर", "Log in": "लॉग इन", "Get started": "सुरू करा",
      "Pune’s smarter scrap network": "पुण्याचे स्मार्ट भंगार नेटवर्क", "Schedule a pickup": "पिकअप ठरवा", "Explore demo": "डेमो पहा",
      "Verified collectors": "सत्यापित संग्राहक", "Fair daily rates": "योग्य दैनिक दर", "Digital tracking": "डिजिटल ट्रॅकिंग",
      "This month’s impact": "या महिन्याचा प्रभाव", "Pickup confirmed": "पिकअप निश्चित झाला", "Simple & transparent": "सोपे आणि पारदर्शक",
      "From doorstep to new purpose": "दारापासून नव्या उपयोगापर्यंत", "Request pickup": "पिकअप विनंती", "We collect": "आम्ही गोळा करतो",
      "Waste gets a new life": "कचऱ्याला नवे जीवन", "Today’s buying rates": "आजचे खरेदी दर", "Know what your scrap is worth": "तुमच्या भंगाराचे मूल्य जाणून घ्या",
      "See all material rates": "सर्व साहित्य दर पहा", "Back to home": "मुख्यपृष्ठावर परत", "Welcome back": "पुन्हा स्वागत",
      "Join the network": "नेटवर्कमध्ये सामील व्हा", "Log in to Waste2Worth": "Waste2Worth मध्ये लॉग इन करा", "Create your account": "तुमचे खाते तयार करा",
      "Customer": "ग्राहक", "Collector": "संग्राहक", "Hub Manager": "हब व्यवस्थापक", "Admin": "प्रशासक", "Email address": "ईमेल पत्ता", "Password": "पासवर्ड",
      "Remember me": "मला लक्षात ठेवा", "Create an account": "खाते तयार करा", "Full name": "पूर्ण नाव", "Phone number": "फोन नंबर", "Address": "पत्ता",
      "City": "शहर", "Pin code": "पिन कोड", "Vehicle number": "वाहन क्रमांक", "Select hub": "हब निवडा", "Create account": "खाते तयार करा",
      "Dashboard": "डॅशबोर्ड", "Market rates": "बाजार दर", "New request": "नवी विनंती", "My requests": "माझ्या विनंत्या",
      "Assigned pickups": "नियुक्त पिकअप", "History": "इतिहास", "Requests": "विनंत्या", "Collectors": "संग्राहक", "Assignments": "नियुक्त्या",
      "Verify & complete": "तपासा आणि पूर्ण करा", "Inventory": "साठा", "Hub requests": "हब विनंत्या", "Users": "वापरकर्ते",
      "Materials & rates": "साहित्य आणि दर", "All requests": "सर्व विनंत्या", "Log out": "लॉग आउट", "REQUESTED": "विनंती केली", "APPROVED": "मंजूर",
      "REJECTED": "नामंजूर", "ON THE WAY": "मार्गावर", "COLLECTED": "गोळा केले", "SUBMITTED TO HUB": "हबमध्ये जमा", "COMPLETED": "पूर्ण",
      "PENDING": "प्रलंबित", "AVAILABLE": "उपलब्ध", "UNAVAILABLE": "अनुपलब्ध", "ACTIVE": "सक्रिय", "Request": "विनंती", "Material": "साहित्य",
      "Hub": "हब", "Pickup": "पिकअप", "Status": "स्थिती", "Action": "कृती", "Active requests": "सक्रिय विनंत्या", "Total recycled": "एकूण पुनर्वापर",
      "Total earned": "एकूण कमाई", "Recent requests": "अलीकडील विनंत्या", "View all": "सर्व पहा", "View": "पहा", "Sell": "विका", "Donate": "दान करा",
      "Continue": "पुढे", "Back": "मागे", "Confirm request": "विनंती निश्चित करा", "Cancel": "रद्द करा", "Approve": "मंजूर करा",
      "Reject": "नामंजूर करा", "Newspaper": "वर्तमानपत्र", "Cardboard": "पुठ्ठा", "Plastic": "प्लास्टिक", "Iron": "लोखंड", "Aluminium": "अ‍ॅल्युमिनियम"
    }
  };
  const HEADLINE = {
    hi: "अपने कचरे को <em>मूल्य</em> में बदलें।",
    mr: "तुमच्या कचऱ्याचे <em>मूल्यात</em> रूपांतर करा."
  };
  const reverse = {};
  Object.values(T).forEach((pack) => Object.keys(pack).forEach((en) => { reverse[pack[en]] = en; }));
  let busy = false, original = null;

  function apply(lang) {
    if (busy) return;
    busy = true;
    const pack = lang === "en" ? {} : T[lang];
    document.documentElement.lang = lang;
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    let n;
    while ((n = walker.nextNode())) {
      const p = n.parentElement;
      if (!p || p.closest(".language-select, script, style, textarea")) continue;
      const value = n.textContent, trimmed = value.trim();
      if (!trimmed) continue;
      const english = reverse[trimmed] || trimmed;
      const out = pack[english] || english;
      if (out !== trimmed) n.textContent = value.replace(trimmed, out);
    }
    document.querySelectorAll("input[placeholder]").forEach((i) => {
      const en = reverse[i.placeholder] || i.placeholder;
      i.placeholder = pack[en] || en;
    });
    const h1 = document.querySelector(".hero h1");
    if (h1) {
      if (original === null) original = h1.innerHTML;
      h1.innerHTML = lang === "en" ? original : HEADLINE[lang];
    }
    busy = false;
  }
  document.addEventListener("DOMContentLoaded", () => {
    const sels = document.querySelectorAll(".language-select select");
    let lang = localStorage.getItem("w2w-language") || "en";
    sels.forEach((s) => {
      s.value = lang;
      s.addEventListener("change", () => {
        lang = s.value; localStorage.setItem("w2w-language", lang);
        sels.forEach((x) => (x.value = lang));
        apply(lang);
      });
    });
    if (lang !== "en") apply(lang);
    new MutationObserver(() => { if (lang !== "en" && !busy) apply(lang); }).observe(document.body, { childList: true, subtree: true });
  });
})();
