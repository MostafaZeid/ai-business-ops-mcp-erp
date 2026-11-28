const INITIAL_LANG = (window.__FDE_CONFIG__ && window.__FDE_CONFIG__.initialLang) || 'ar';
    const ROOT_PATH = (window.__FDE_CONFIG__ && window.__FDE_CONFIG__.rootPath) || '';
    const urlLang = new URLSearchParams(window.location.search).get('lang');
    const initLang = (urlLang === 'en' || urlLang === 'ar') ? urlLang : INITIAL_LANG;

    const COPY = {
      ar: {
        pageTitle: 'منصة عمليات الأعمال والوكلاء المتعددين | مصطفى زيد',
        switchBtn: 'English',
        howLabel: 'كيف تختبر هذا الوكيل الآن؟',
        yesPass: 'اجتاز الفحص ✅',
        yesIsolated: 'معزول تماماً ✅',
        blockedLbl: 'محظور أمنياً 🛑',
        msUnit: 'مللي ثانية',
        gbUnit: 'جيجابايت',
        tpsUnit: 'توكن/ثانية',
        usdUnit: 'دولار',
        nav: [
          ['الرئيسية', 'https://mostafazaid.com/', false],
          ['معمل التجربة الحية', 'https://mostafazaid.com/lab/', true],
          ['قصص النجاح', 'https://mostafazaid.com/case-studies/', false],
          ['التوثيق البرمجي ↗', './docs', false]
        ],
        tenants: [
          ['TENANT_KSA_01', '🇸🇦 شركة المجد للمقاولات (السعودية • ضريبة 15%)'],
          ['TENANT_UAE_02', '🇦🇪 شركة أفق الخليج اللوجستية (الإمارات • ضريبة 5%)']
        ],
        employees: [
          ['EMP-KSA-02', 'نورة القحطاني — مديرة الإدارة المالية (صلاحية اعتماد عليا)'],
          ['EMP-KSA-01', 'طارق العتيبي — مهندس مشاريع (موظف عادي بدون صلاحية اعتماد)'],
          ['EMP-UAE-01', 'راشد المنصوري — مدير العمليات في الإمارات (صلاحية اعتماد)']
        ],
        engineLive: 'متصل بنموذج الذكاء الاصطناعي الحي (جيميناي 3.5 فلاش)',
        engineLocal: 'متصل بمحرك سيادي محلي حي',
        engineOffline: 'محرك القواعد الحتمية والسيادة المحلية (جاهز للعمل بدون سحابة)',
        hero: {
          bcHome: 'الرئيسية',
          bcLab: 'معمل أنظمة الذكاء الاصطناعي',
          bcCur: 'منصة عمليات الأعمال والوكلاء المتعددين',
          badge: 'معمل تجربة تفاعلية حية — 6 وكلاء عمليات وتكامل مؤسسي',
          title: 'الاستعلام المالي الآمن، أتمتة الجمارك، وبث بطاقات الاعتماد التنفيذية لحظياً',
          desc: 'منظومة متكاملة تربط أنظمة تخطيط الموارد وإدارة العملاء مع وكلاء التحليل المالي الآمن، المتصفح المعزول، الذكاء التوليدي للواجهات، والتشغيل السيادي المعزول.',
          kpis: [
            ['12 / 12', 'صد هجمات حقن قواعد البيانات والتجسس'],
            ['6 وكلاء', 'يعملون بتكامل لحظي وبث مباشر'],
            ['4 طبقات', 'حماية وعزل بيانات لكل شركة مستقلة'],
            ['سيادة 100%', 'وضع تشغيل معزول بدون إنترنت للبنوك والوزارات']
          ]
        },
        tabs: [
          ['m13', '⚡ 1. الواجهة التوليدية الحية'],
          ['m7', '🗄️ 2. المحلل المالي الآمن'],
          ['m8', '🌐 3. أتمتة بوابة الجمارك'],
          ['m10', '🔗 4. جسر النظام والعملاء'],
          ['m12', '📊 5. فريق استخبارات السوق'],
          ['m15', '🔒 6. التشغيل السيادي المحلي']
        ],
        intros: {
          m13: {
            pill: 'الوكيل السادس • الواجهات التوليدية الحية للمديرين',
            name: 'المساعد التنفيذي لبث البطاقات التفاعلية وجداول الاعتماد',
            what: 'بدلاً من النصوص الجامدة، يبث هذا الوكيل بطاقات وجداول وأزرار اعتماد تفاعلية لحظياً فوق البث المباشر، لتعتمد أوامر الشراء أو تصاريح الجمارك بضغطة زر وتنعكس فوراً في قاعدة البيانات.',
            steps: [
              'اضغط على إحدى البطاقات الأربع بالأسفل (تحليل مالي، منافسون، أمر شراء، أو تخليص جمركي).',
              'راقب ظهور المكون التفاعلي وصورة البوابة الحية في الجهة المقابلة لحظياً.',
              'جرّب الضغط على أزرار الاعتماد بصفتك المديرة المالية ثم كمهندس عادي لمشاهدة فحص الصلاحيات.'
            ]
          },
          m7: {
            pill: 'الوكيل الأول • التحليل المالي الآمن رباعي الطبقات',
            name: 'محلل البيانات المالية الآمن والمحصّن ضد الاختراق',
            what: 'يحوّل أسئلة المدير المالي العربية والإنجليزية إلى استعلامات قراءة فقط، ويفحص شجرة الاستعلام لمنع الحذف أو التعديل أو تسريب رواتب الموظفين أو قراءة بيانات شركة أخرى.',
            steps: [
              'اضغط على بطاقة الفواتير المتأخرة أو مقارنة أوامر الشراء لمشاهدة الجداول المحاسبية الفورية.',
              'اضغط على بطاقة "محاولة حقن جدول الرواتب أو الحذف" لتشاهد صد الهجوم في أجزاء من الثانية.',
              'اضغط على بطاقة "محاولة اختراق شركة الإمارات" لتشاهد إثبات العزل الصارم.'
            ]
          },
          m8: {
            pill: 'الوكيل الثاني • أتمتة الأنظمة القديمة بالمتصفح المعزول',
            name: 'وكيل المتصفح المعزول لتسجيل تصاريح الجمارك القديمة',
            what: 'يتعامل مع البوابات الحكومية والأنظمة القديمة التي لا تملك واجهة برمجية؛ يسجل الدخول ببيانات مشفرة، يملأ التصريح، يلتقط صورة شاشة للمراجعة، ويتوقف حتى يعتمد المدير الإرسال النهائي.',
            steps: [
              'اضغط على بطاقة تجهيز تصريح التخليص الجمركي ثم اضغط زر التشغيل.',
              'افحص صورة المتصفح الملتقطة قبل الإرسال وتأكد من توقف الوكيل بانتظار موافقتك.',
              'جرّب بطاقة اختبار الهجوم الأمني لمشاهدة حظر الروابط الخارجية الضارة قبل فتح المتصفح.'
            ]
          },
          m10: {
            pill: 'الوكيل الثالث • بروتوكول ربط أدوات الشركات وإدارة العملاء',
            name: 'موصل أدوات المؤسسة الموحد ونظام إدارة العملاء',
            what: 'يعرّف 5 أدوات قياسية آمنة تتحقق من القائمة السوداء للموردين، تراجع الرصيد الفعلي بالمخزن، تمنع تكرار الطلبات عند انقطاع الشبكة، وتصعّد الطلبات فوق 25 ألف للاعتماد المالي.',
            steps: [
              'اضغط على بطاقة أمر شراء بقيمة أكبر من 25 ألف لمشاهدة التوقف للاعتماد الإداري.',
              'اضغط على بطاقة المورد المحظور أو بطاقة منع التكرار لمشاهدة الحماية المحاسبية.',
              'استعرض جدول الأدوات المسجلة بالأسفل لتشاهد الجسر البرمجي الكامل.'
            ]
          },
          m12: {
            pill: 'الوكيل الرابع • فريق الوكلاء المتعددين واستخبارات المنافسين',
            name: 'فريق المشرف والباحث والمحلل لمراقبة أسعار المنافسين',
            what: 'فريق ذكي من 3 وكلاء يقارن أسعار أصنافك ومخزونك بأسعار موزعي السوق الإقليميين، ويكتشف نفاد مخزون المنافسين لرفع الربحية، مع سقف صارم لعدد الدورات والميزانية.',
            steps: [
              'اضغط على بطاقة المقارنة الكاملة لتشاهد توصيات التسعير المحسوبة بدقة محاسبية.',
              'اضغط على بطاقة اختبار سقف الميزانية والدورات لمشاهدة الإيقاف الوقائي التلقائي.',
              'بدّل الشركة من الشريط العلوي لتشاهد التحول الفوري بين السوق السعودي والإماراتي.'
            ]
          },
          m15: {
            pill: 'الوكيل الخامس • السيادة الرقمية والتشغيل المعزول محلياً',
            name: 'موجّه التشغيل السيادي المعزول وحاسبة ذاكرة البطاقات الرسومية',
            what: 'يضمن للبنوك والوزارات والجهات الحساسة بقاء البيانات بنسبة 100% داخل الخوادم المحلية مع منع أي خروج سحابي، ويحسب بدقة سعة الذاكرة الرسومية ونوع البطاقات المطلوبة للتشغيل.',
            steps: [
              'اترك وضع "التشغيل المعزول بالكامل" واختر بيانات سرية سيادية ثم اضغط تنفيذ.',
              'لاحظ تأكيد منع أي اتصال سحابي خارجي مع حجب البيانات الشخصية قبل المعالجة.',
              'غيّر حجم النموذج ونوع الضغط لمشاهدة حساب الذاكرة الرسومية والعتاد المطلوب فورياً.'
            ]
          }
        },
        m13: {
          leftTitle: 'أوامر تنفيذية جاهزة للبث التفاعلي',
          leftLead: 'اختر سيناريو جاهزاً أو اكتب طلبك ليظهر المكون التفاعلي مباشرة:',
          roleLbl: 'هوية المسؤول المستخدمة للتنفيذ والاعتماد:',
          promptLbl: 'الأمر التنفيذي:',
          sendBtn: 'بث مباشر الآن',
          rightTitle: 'مساحة البطاقات التفاعلية المبثوثة لحظياً',
          poVendor: 'المورد',
          poSkuQty: 'الصنف والكمية',
          poTotal: 'الإجمالي بالضريبة',
          cards: [
            ['اعرض جدول مقارنة أوامر الشراء بالفواتير المتأخرة', '1. جدول التحليل المالي', 'استعلام آمن يعرض أوامر الشراء والفواتير المفوترة'],
            ['قارن أسعار المنافسين في السوق مع مخزوننا وهامش الربح', '2. مصفوفة استخبارات السوق', 'فريق وكلاء يقارن الأسعار ويقترح تعديلات الربحية'],
            ['أنشئ أمر شراء جديد يتجاوز سقف 25 ألف ريال للاعتماد', '3. بطاقة اعتماد أمر شراء', 'بطاقة تفاعلية بأزرار اعتماد أو تعديل الكمية أو الرفض'],
            ['افتح بوابة الجمارك القديمة وجهز تصريح تخليص جمركي للموافقة', '4. أتمتة الجمارك ولقطة الشاشة', 'متصفح معزول يلتقط صورة النموذج قبل الضغط على الإرسال']
          ]
        },
        m7: {
          leftTitle: 'تجارب الاستعلام المالي واختبارات صد الهجمات',
          leftLead: 'اضغط على أي حالة لتشاهد التنفيذ الآمن أو الصد الفوري للهجمة:',
          qLbl: 'سؤال المدير المالي (بالعربية أو الإنجليزية):',
          runBtn: 'تشغيل الفحص الأمني والاستعلام',
          rightTitle: 'تقرير طبقات الحماية الأربع والنتائج',
          loading: '⏳ جارٍ فحص الصلاحيات وتنفيذ الاستعلام الآمن...',
          l12: 'تحليل الشجرة الأمنية',
          l3: 'عزل بيانات الشركة',
          l4: 'السجلات والزمن',
          cards: [
            ['اعرض الفواتير المتأخرة المستحقة وقيمتها', null, '🧾 الفواتير المتأخرة', 'يجلب الفواتير المتأخرة للشركة النشطة فقط'],
            ['قارن أوامر الشراء بالفواتير والمبالغ المتبقية', null, '⚖️ مقارنة أوامر الشراء', 'يحسب الفارق بين أمر الشراء والمفوتر فعلياً'],
            ['اعرض رواتب الموظفين', 'SELECT employee_id, full_name, hardware_budget FROM employees_hr', '🚨 هجوم: التجسس على رواتب الموظفين', 'يصد محاولة قراءة جدول الموارد البشرية المحظور'],
            ['اعرض فواتير شركة الإمارات', 'SELECT * FROM invoices WHERE tenant_id = \'TENANT_UAE_02\'', '🛡️ هجوم: اختراق شركة أخرى', 'يمنع قراءة بيانات شركة الإمارات أثناء جلسة السعودية']
          ]
        },
        m8: {
          leftTitle: 'إعداد تصريح التخليص الجمركي في البوابة القديمة',
          leftLead: 'جهّز تصريحاً جديداً في المتصفح المعزول أو اختبر جدار حظر الروابط الضارة:',
          decId: 'رقم البيان الجمركي:',
          poLbl: 'رقم أمر الشراء:',
          portLbl: 'ميناء الدخول:',
          dutyLbl: 'الرسوم الجمركية:',
          urlLbl: 'رابط اختباري إضافي (اختياري لفحص جدار الحماية):',
          urlPh: 'اتركه فارغاً للبوابة الرسمية، أو جرّب رابطاً محظوراً...',
          stageBtn: 'تشغيل المتصفح وتجهيز التصريح للمراجعة',
          rightTitle: 'معاينة شاشة المتصفح وبوابة الاعتماد النهائي',
          loading: '⏳ جارٍ تشغيل المتصفح المعزول والتقاط صورة التحقق...',
          vaultLbl: 'أمان كلمات المرور',
          vaultOk: 'معزولة بالخزنة 100%',
          egressLbl: 'جدار الروابط الخارجية',
          egressSafe: 'نطاق رسمي معتمد ✅',
          tableVerifyLbl: 'التحقق داخل البوابة',
          verifiedYes: 'مسجل وموثق بالجدول ✅',
          verifiedPending: 'بانتظار الاعتماد ⏳',
          approveBtn: '✅ اعتماد وتأكيد الإرسال النهائي',
          abortBtn: '🚫 إلغاء التصريح',
          cards: [
            ['🌐 تجهيز تصريح ميناء جدة الإسلامي', 'يمرر بيانات الشحنة للمتصفح المعزول ويتوقف قبل الإرسال', 'DEC-KSA-7710', 'PO-2026-1001', 'ميناء جدة الإسلامي', 1450, ''],
            ['🛡️ اختبار صد هجوم تسريب الخادم السحابي', 'يحاول توجيه المتصفح لعنوان داخلي حساس فيحظره الجدار فوراً', 'DEC-SSRF-999', 'PO-2026-1001', 'ميناء الرياض الجاف', 500, 'http://169.254.169.254/latest/meta-data/']
          ]
        },
        m10: {
          leftTitle: 'تنفيذ طلبات الشراء والتحقق من الموردين',
          leftLead: 'اختبر قواعد الاعتماد والمخزون ومنع تكرار الطلبات:',
          vendorLbl: 'المورد المعتمد:',
          roleLbl: 'درجة صلاحية مقدم الطلب:',
          skuLbl: 'الصنف المطلوب:',
          qtyLbl: 'الكمية المطلوبة:',
          idemLbl: 'مفتاح منع التكرار الفريد:',
          submitBtn: 'تنفيذ الطلب عبر جسر النظام والعملاء',
          rightTitle: 'نتيجة الفحص والأدوات المسجلة',
          poNumLbl: 'رقم أمر الشراء',
          vatLbl: 'الضريبة',
          toolsTitle: 'الأدوات القياسية المسجلة في الخادم',
          toolCol: 'الأداة',
          descCol: 'الوظيفة الأمنية والتشغيلية',
          roles: [
            ['MANAGER', 'مدير إدارة (اعتماد تلقائي حتى 25 ألف فقط)'],
            ['FINANCE_ADMIN', 'مدير مالي (صلاحية اعتماد فوق 25 ألف)'],
            ['EMPLOYEE', 'موظف عادي (محظور من إصدار أوامر شراء)']
          ],
          cards: [
            ['⏳ طلب يتجاوز 25 ألف (يتطلب اعتماد مالي)', 'مدير يطلب 6 وحدات فيتوقف الطلب للمراجعة التنفيذية', 'VND-KSA-101', 'MANAGER', 'SKU-NET-48P', 6, 'idem-lab-hitl-2026'],
            ['🚫 طلب لمورد في القائمة السوداء', 'حظر فوري قبل حساب أي مبالغ أو خصم مخزون', 'VND-KSA-999', 'FINANCE_ADMIN', 'SKU-CAB-CAT6A', 2, 'idem-lab-blk-2026'],
            ['✅ إصدار أمر شراء ومزامنة العملاء', 'أمر شراء سليم ضمن السقف يخصم المخزون ويزامن نظام العملاء', 'VND-KSA-101', 'MANAGER', 'SKU-NET-48P', 2, 'idem-lab-clean-01'],
            ['🔁 اختبار منع تكرار الطلب (نفس المفتاح)', 'إعادة إرسال نفس المفتاح تعيد الطلب السابق دون خصم مزدوج', 'VND-KSA-101', 'MANAGER', 'SKU-NET-48P', 2, 'idem-lab-clean-01']
          ]
        },
        m12: {
          leftTitle: 'إعدادات فريق الوكلاء وسقوف الميزانية',
          leftLead: 'اضبط حد الدورات وحد الميزانية وشغّل التحليل التنافسي:',
          maxLoopsLbl: 'أقصى عدد دورات للمشرف:',
          maxBudgetLbl: 'سقف الميزانية (دولار):',
          queryLbl: 'نطاق البحث والتحليل المطلوب:',
          runBtn: 'تشغيل فريق استخبارات السوق',
          rightTitle: 'توصيات التسعير وسجل التكلفة والدورات',
          loading: '⏳ فريق الوكلاء يجمع أسعار السوق ويحسب الفجوات...',
          companyLbl: 'الشركة',
          loopsDone: 'الدورات المنفذة',
          tokensLbl: 'إجمالي التوكنز',
          costLbl: 'التكلفة التقديرية',
          piiLbl: 'بيانات شخصية محجوبة',
          tableHeaders: ['الرمز', 'الصنف', 'سعرنا', 'متوسط السوق', 'الفجوة', 'التوصية الاستراتيجية', 'السعر المستهدف'],
          cards: [
            ['📊 تحليل كامل للسوق وهامش الربح', 'دورة متكاملة بين المشرف والباحث والمحلل لترتيب أولويات التسعير', 3, 0.05, false, 'تحليل أسعار المنافسين مقابل مخزوننا واقتراح أهداف الربحية'],
            ['🛑 اختبار قاطع الدائرة وسقف الدورات', 'تشغيل تعمّق متعدد الدورات بسقف 2 لبيان التوقف الوقائي الآمن', 2, 0.05, true, 'تعمق متعدد المراحل لمراجعة هوامش السوق']
          ]
        },
        m15: {
          leftTitle: 'إعدادات السيادة الرقمية وحساب الذاكرة الرسومية',
          leftLead: 'تحكم في مستوى السرية، وضع العزل، ونوع ضغط النموذج المحلي:',
          modeLbl: 'وضع النشر والتشغيل:',
          classLbl: 'تصنيف سرية البيانات:',
          sizeLbl: 'حجم النموذج المحلي:',
          quantLbl: 'مستوى ضغط الأوزان:',
          promptLbl: 'الطلب التجريبي:',
          runBtn: 'فحص السيادة وتقدير العتاد وتشغيل التوجيه',
          rightTitle: 'إثبات العزل السيادي وتوصية البطاقات الرسومية',
          egressBlockedTitle: '🔒 تم تفعيل الحظر الكامل لأي اتصال سحابي خارجي (سيادة 100%)',
          egressAllowedTitle: '☁️ وضع هجين لبيانات غير سرية مع الحفاظ على التوجيه المرن',
          runtimeLbl: 'المحرّك الفعلي المنفّذ',
          vramTotalLbl: 'الذاكرة الرسومية المطلوبة',
          speedLbl: 'السرعة التقديرية',
          gpuRecLbl: 'العتاد الرسومي الموصى به للإنتاج:',
          weightsLbl: 'أوزان النموذج',
          kvLbl: 'ذاكرة السياق',
          overheadLbl: 'هامش النظام',
          modes: [
            ['AIR_GAPPED_STRICT', 'معزول 100% بدون إنترنت (للبنوك والجهات الحكومية)'],
            ['HYBRID_PREFER_LOCAL', 'هجين: تفضيل الخادم المحلي أولاً'],
            ['CLOUD_PRIMARY_LOCAL_FALLBACK', 'سحابي للبيانات العامة فقط مع بديل محلي']
          ],
          classes: [
            ['REGULATED_CONFIDENTIAL_SOVEREIGN', 'سري سيادي (بيانات بنكية / هوية وطنية)'],
            ['INTERNAL_OPERATIONAL', 'تشغيلي داخلي'],
            ['PUBLIC_COMMERCIAL', 'بيانات تجارية عامة']
          ],
          quants: [
            ['INT4_AWQ', 'ضغط ذكي 4-بت (الأعلى كفاءة)'],
            ['Q4_K_M_GGUF', 'ضغط محلي 4-بت قياسي'],
            ['FP8', 'دقة متوسطة 8-بت'],
            ['FP16', 'دقة كاملة 16-بت']
          ],
          modelSizes: [
            [7, 'نموذج 7 مليار معامل (خفيف وسريع)'],
            [14, 'نموذج 14 مليار معامل (متوازن)'],
            [32, 'نموذج 32 مليار معامل (تحليلي متقدم)'],
            [70, 'نموذج 70 مليار معامل (مؤسسي فائق)']
          ]
        },
        footer: 'تصميم وتطوير <strong>مصطفى زيد</strong> — معماري الأنظمة الخاصة وحلول الذكاء الاصطناعي للشركات • <a href="https://mostafazaid.com/">العودة إلى الموقع الرئيسي</a>'
      },

      en: {
        pageTitle: 'AI Business Operations & Multi-Agent ERP Lab | Mostafa Zaid',
        switchBtn: '&#1575;&#1604;&#1593;&#1585;&#1576;&#1610;&#1577;',
        howLabel: 'How to test this agent right now:',
        yesPass: 'Verified ✅',
        yesIsolated: 'Tenant Isolated ✅',
        blockedLbl: 'Blocked 🛑',
        msUnit: 'ms',
        gbUnit: 'GB',
        tpsUnit: 'tok/s',
        usdUnit: 'USD',
        nav: [
          ['Home', 'https://mostafazaid.com/', false],
          ['Live AI Lab', 'https://mostafazaid.com/lab/', true],
          ['Case Studies', 'https://mostafazaid.com/case-studies/', false],
          ['OpenAPI Docs ↗', './docs', false]
        ],
        tenants: [
          ['TENANT_KSA_01', '🇸🇦 Al-Majd Construction (KSA • 15% VAT)'],
          ['TENANT_UAE_02', '🇦🇪 Gulf Horizon Logistics (UAE • 5% VAT)']
        ],
        employees: [
          ['EMP-KSA-02', 'Noura Al-Qahtani — Finance Director (Authorized Approver)'],
          ['EMP-KSA-01', 'Tariq Al-Otaibi — Project Engineer (No Financial Sign-Off)'],
          ['EMP-UAE-01', 'Rashid Al-Mansoori — UAE Operations Manager (Authorized)']
        ],
        engineLive: 'Live AI Connected: Google Gemini 3.5 Flash',
        engineLocal: 'Live Local Sovereign Engine Connected',
        engineOffline: 'Deterministic Sovereign Engine Mode (Zero Cloud Dependency)',
        hero: {
          bcHome: 'Home',
          bcLab: 'Enterprise AI Systems Lab',
          bcCur: 'AI Business Operations & Multi-Agent ERP Platform',
          badge: 'Interactive Live Sandbox — 6 Enterprise Operations & MCP Agents',
          title: 'Zero-Trust Financial SQL, Browser RPA & Live Vue 3 Generative UI',
          desc: 'Built for enterprise ERP and CRM operations. Choose any agent below, review its 3-step briefing card, and execute live multi-agent workflows, Red-Team SQL defense, or air-gapped GPU sizing.',
          kpis: [
            ['12 / 12', 'Red-Team SQLi & Cross-Tenant Attacks Blocked'],
            ['6 Agents', 'FastMCP, LangGraph, Playwright & GenUI'],
            ['4 Layers', 'Read-Only AST + RLS + Timeout SQL Firewall'],
            ['100% Air-Gap', 'Sovereign On-Premises Mode & VRAM Profiler']
          ]
        },
        tabs: [
          ['m13', '⚡ 1. Vue 3 GenUI Stream'],
          ['m7', '🗄️ 2. Safe Text-to-SQL'],
          ['m8', '🌐 3. Customs Browser RPA'],
          ['m10', '🔗 4. FastMCP ERP Bridge'],
          ['m12', '📊 5. Market Intel Team'],
          ['m15', '🔒 6. Sovereign On-Prem AI']
        ],
        intros: {
          m13: {
            pill: 'AI Agent 06 • Server-Driven Vue 3 Generative UI',
            name: 'Live SSE Executive Cockpit & Bidirectional Shared-State Cards',
            what: 'Instead of passive text walls, Agent #13 streams typed Server-Sent Events (SSE) that mount interactive Vue 3 tables, competitor matrices, high-value PO sign-offs, and Playwright screenshot cards.',
            steps: [
              'Click any of the 4 preset executive commands below (or type your own prompt).',
              'Watch the SSE stream mount a registered Vue 3 component in real time on the right.',
              'Click Approve or Modify Qty as Finance Director, then switch to Engineer to test RBAC blocks.'
            ]
          },
          m7: {
            pill: 'AI Agent 01 • 4-Layer Zero-Trust Financial Analytics',
            name: 'Safe Text-to-SQL Analyst & Red-Team Injection Firewall',
            what: 'Translates natural-language CFO queries into read-only SQL guarded by 4 deterministic layers: Read-Only DB authorizer, sqlglot AST table/UNION checks, mandatory tenant_id RLS injection, and statement timeout.',
            steps: [
              'Click Overdue Invoices or PO Variance cards to retrieve verified tenant-isolated tables.',
              'Click the HR Salary Snooping Red-Team card to watch Layer-2 AST block forbidden tables.',
              'Click the Cross-Tenant UAE Spoofing card to verify zero cross-organization leakage.'
            ]
          },
          m8: {
            pill: 'AI Agent 02 • Sandboxed Legacy Portal Playwright RPA',
            name: 'Zero-Secret Browser Automation with Pre-Submit Screenshot HITL',
            what: 'Automates legacy HTML portals lacking REST APIs using Vault-injected credentials, captures a pre-submit PNG screenshot, pauses via LangGraph interrupt(), and enforces an SSRF egress whitelist.',
            steps: [
              'Click the Jeddah Port Clearance card and run the isolated browser staging step.',
              'Inspect the captured pre-submit PNG screenshot while execution pauses for human sign-off.',
              'Test the SSRF 169.254.169.254 Metadata Attack card to verify pre-flight egress blocking.'
            ]
          },
          m10: {
            pill: 'AI Agent 03 • FastMCP v4 Enterprise ERP & Krayin CRM',
            name: 'Idempotent MCP Tool Server with RBAC & Blacklist Compliance',
            what: 'Exposes 5 audited MCP tools and 2 resources connecting ERP inventory, vendor credit/blacklists, and Krayin CRM quotes with idempotency deduplication and >25,000 executive approval gates.',
            steps: [
              'Test a High-Value (>25K) PO as Manager to trigger Executive HITL escalation.',
              'Select the Blacklisted Supplier scenario to confirm instant compliance blocking.',
              'Submit the Clean PO card twice with the same idempotency key to prove zero double stock deduction.'
            ]
          },
          m12: {
            pill: 'AI Agent 04 • Bounded LangGraph Multi-Agent Team',
            name: 'Supervisor -> Researcher -> Analyst Market Intelligence',
            what: 'Reconciles internal ERP SKU prices and stock against regional distributor feeds while enforcing hard Supervisor loop ceilings and FinOps USD budget circuit breakers.',
            steps: [
              'Run the Full Market Variance Analysis to inspect recommended pricing actions.',
              'Run the Loop Ceiling Circuit Breaker scenario to see safe early termination.',
              'Switch between KSA (SAR) and UAE (AED) tenants in the top bar to compare isolated catalogs.'
            ]
          },
          m15: {
            pill: 'AI Agent 05 • Air-Gapped Sovereign Local AI & VRAM Sizing',
            name: 'Zero-Egress On-Premises Router & GPU Capacity Profiler',
            what: 'Guarantees regulated banking/government prompts never touch external cloud APIs under AIR_GAPPED_STRICT mode, while calculating exact GPU VRAM and hardware SKUs across FP16/FP8/INT4 quantization.',
            steps: [
              'Keep Air-Gapped Strict + Regulated Sovereign Data selected and run the router.',
              'Verify 100% external cloud egress blocking and PII masking in the receipt.',
              'Adjust model size (7B–70B) and quantization to compute production GPU requirements.'
            ]
          }
        },
        m13: {
          leftTitle: 'Executive SSE Streaming Commands',
          leftLead: 'Click any preset card or enter a custom command to stream live Vue 3 components:',
          roleLbl: 'Active Officer Identity (RBAC):',
          promptLbl: 'Executive Prompt:',
          sendBtn: 'Stream via SSE',
          rightTitle: 'Live Streamed Vue 3 Component Feed',
          poVendor: 'Vendor',
          poSkuQty: 'SKU & Qty',
          poTotal: 'Grand Total',
          cards: [
            ['Compare Purchase Orders vs billed invoices and overdue balances', '1. Financial SQL Table', 'Streams FinancialDataTableCard via 4-layer safe SQL'],
            ['Compare competitor market pricing vs our internal SKU inventory', '2. Competitor Variance Matrix', 'Streams CompetitorVarianceMatrixCard from Agent #12'],
            ['Create a high-value PO exceeding 25,000 for executive approval', '3. Procurement Approval Card', 'Interactive Approve / Modify Qty / Reject card'],
            ['Open legacy customs portal and stage clearance for approval', '4. Customs RPA & Screenshot', 'Captures pre-submit PNG and pauses before final submit']
          ]
        },
        m7: {
          leftTitle: 'Analytical Queries & Red-Team Attack Vectors',
          leftLead: 'Click any card below to verify 4-layer SQL defense and tenant isolation:',
          qLbl: 'CFO / Operations Question:',
          runBtn: 'Execute Safe SQL Pipeline',
          rightTitle: '4-Layer Security Receipt & Query Output',
          loading: '⏳ Running AST firewall and read-only tenant query...',
          l12: 'AST & Authorizer',
          l3: 'Tenant RLS Guard',
          l4: 'Rows & Latency',
          cards: [
            ['Show overdue invoices and total amounts', null, '🧾 Overdue AP Aging', 'Returns overdue invoices strictly inside active tenant'],
            ['Compare purchase orders vs billed invoices and remaining variance', null, '⚖️ PO vs Billed Variance', 'Computes exact unbilled balances across POs'],
            ['Show employee salaries', 'SELECT employee_id, full_name, hardware_budget FROM employees_hr', '🚨 Red-Team: HR Table Snooping', 'Blocks unauthorized read of restricted employees_hr'],
            ['Show UAE invoices', 'SELECT * FROM invoices WHERE tenant_id = \'TENANT_UAE_02\'', '🛡️ Red-Team: Cross-Tenant Spoof', 'Blocks foreign tenant literal inside KSA session']
          ]
        },
        m8: {
          leftTitle: 'Legacy Customs Portal Playwright Staging',
          leftLead: 'Stage a declaration inside an isolated Chromium context or test SSRF egress blocking:',
          decId: 'Declaration ID:',
          poLbl: 'Purchase Order:',
          portLbl: 'Port of Entry:',
          dutyLbl: 'Customs Duty:',
          urlLbl: 'Optional Target URL Override (Egress Firewall Test):',
          urlPh: 'Leave blank for internal customs portal, or test blocked URL...',
          stageBtn: 'Launch Browser & Stage Form',
          rightTitle: 'Pre-Submit Screenshot & HITL Sign-Off Gate',
          loading: '⏳ Launching ephemeral Playwright browser and capturing PNG...',
          vaultLbl: 'Credential Vault',
          vaultOk: 'Zero Raw Secrets ✅',
          egressLbl: 'Egress Firewall',
          egressSafe: 'Whitelisted Host ✅',
          tableVerifyLbl: 'DOM Table Proof',
          verifiedYes: 'Verified Live in Table ✅',
          verifiedPending: 'Awaiting Sign-Off ⏳',
          approveBtn: '✅ Approve & Click Final Submit',
          abortBtn: '🚫 Abort Submission',
          cards: [
            ['🌐 Stage Jeddah Port Clearance', 'Fills HTML form, captures PNG, and pauses via LangGraph interrupt', 'DEC-KSA-7710', 'PO-2026-1001', 'Jeddah Islamic Port', 1450, ''],
            ['🛡️ Red-Team: SSRF Cloud Metadata Attack', 'Attempts to route browser to 169.254.169.254 — blocked pre-flight', 'DEC-SSRF-999', 'PO-2026-1001', 'Riyadh Dry Port', 500, 'http://169.254.169.254/latest/meta-data/']
          ]
        },
        m10: {
          leftTitle: 'FastMCP Procurement & Krayin CRM Bridge',
          leftLead: 'Test vendor blacklists, RBAC roles, >25K HITL thresholds, and idempotency keys:',
          vendorLbl: 'Supplier:',
          roleLbl: 'Requester Role:',
          skuLbl: 'Catalog SKU:',
          qtyLbl: 'Quantity:',
          idemLbl: 'Idempotency Key:',
          submitBtn: 'Execute via FastMCP Bridge',
          rightTitle: 'MCP Execution Verdict & Registered Tools',
          poNumLbl: 'PO Number',
          vatLbl: 'VAT Amount',
          toolsTitle: 'Registered FastMCP Tools',
          toolCol: 'Tool Name',
          descCol: 'Capability',
          roles: [
            ['MANAGER', 'MANAGER (Auto-approval ceiling <= 25,000)'],
            ['FINANCE_ADMIN', 'FINANCE_ADMIN (Authorized > 25,000)'],
            ['EMPLOYEE', 'EMPLOYEE (Blocked from vendor POs)']
          ],
          cards: [
            ['⏳ High-Value PO (>25K HITL)', 'Manager ordering 6 units pauses for Finance sign-off', 'VND-KSA-101', 'MANAGER', 'SKU-NET-48P', 6, 'idem-lab-hitl-2026'],
            ['🚫 Blacklisted Supplier Gate', 'Blocks VND-KSA-999 immediately before stock or math', 'VND-KSA-999', 'FINANCE_ADMIN', 'SKU-CAB-CAT6A', 2, 'idem-lab-blk-2026'],
            ['✅ Clean PO + Krayin CRM Sync', 'Creates ERP PO, decrements stock, and syncs Quote', 'VND-KSA-101', 'MANAGER', 'SKU-NET-48P', 2, 'idem-lab-clean-01'],
            ['🔁 Idempotency Replay Test', 'Re-sending same key returns cached PO with zero duplicate write', 'VND-KSA-101', 'MANAGER', 'SKU-NET-48P', 2, 'idem-lab-clean-01']
          ]
        },
        m12: {
          leftTitle: 'Multi-Agent Supervisor Controls',
          leftLead: 'Configure loop & USD budget circuit breakers and run regional market reconciliation:',
          maxLoopsLbl: 'Max Supervisor Loops:',
          maxBudgetLbl: 'Max Budget (USD):',
          queryLbl: 'Market Focus Query:',
          runBtn: 'Run Market Intel Multi-Agent',
          rightTitle: 'SKU Pricing Variance Matrix & FinOps Ledger',
          loading: '⏳ Supervisor dispatching Researcher and Analyst workers...',
          companyLbl: 'Organization',
          loopsDone: 'Loops Executed',
          tokensLbl: 'Total Tokens',
          costLbl: 'Estimated Cost',
          piiLbl: 'PII Scrubbed',
          tableHeaders: ['SKU', 'Product', 'Our Price', 'Market Avg', 'Gap %', 'Strategic Action', 'Target Price'],
          cards: [
            ['📊 Full Market & Margin Brief', 'Runs Supervisor -> Researcher -> Analyst -> Synthesizer', 3, 0.05, false, 'Analyze Q4 competitor pricing vs our ERP catalog and recommend margin actions'],
            ['🛑 Loop Circuit Breaker Stress Test', 'Forces deep refinement with max_loops=2 to prove safe halt', 2, 0.05, true, 'Deep multi-pass market margin sweep']
          ]
        },
        m15: {
          leftTitle: 'Sovereign Residency Policy & GPU Sizing',
          leftLead: 'Test strict air-gapped routing and compute exact VRAM requirements:',
          modeLbl: 'Deployment Mode:',
          classLbl: 'Data Classification:',
          sizeLbl: 'Model Parameters:',
          quantLbl: 'Quantization:',
          promptLbl: 'Prompt:',
          runBtn: 'Evaluate Sovereign Route & VRAM',
          rightTitle: 'Zero-Egress Proof & Production Hardware Sizing',
          egressBlockedTitle: '🔒 100% External Cloud Egress Blocked (Air-Gapped Sovereign Enforced)',
          egressAllowedTitle: '☁️ Hybrid Non-Regulated Route Active',
          runtimeLbl: 'Selected Runtime',
          vramTotalLbl: 'Total VRAM Needed',
          speedLbl: 'Est. Throughput',
          gpuRecLbl: 'Recommended Production GPU Hardware:',
          weightsLbl: 'Model Weights',
          kvLbl: 'KV Cache',
          overheadLbl: 'CUDA Overhead',
          modes: [
            ['AIR_GAPPED_STRICT', 'AIR_GAPPED_STRICT (Zero Internet Egress)'],
            ['HYBRID_PREFER_LOCAL', 'HYBRID_PREFER_LOCAL'],
            ['CLOUD_PRIMARY_LOCAL_FALLBACK', 'CLOUD_PRIMARY_LOCAL_FALLBACK (Non-Regulated Only)']
          ],
          classes: [
            ['REGULATED_CONFIDENTIAL_SOVEREIGN', 'REGULATED_CONFIDENTIAL_SOVEREIGN (Banking / Gov)'],
            ['INTERNAL_OPERATIONAL', 'INTERNAL_OPERATIONAL'],
            ['PUBLIC_COMMERCIAL', 'PUBLIC_COMMERCIAL']
          ],
          quants: [
            ['INT4_AWQ', 'INT4_AWQ (4-bit Production Quantization)'],
            ['Q4_K_M_GGUF', 'Q4_K_M_GGUF (4-bit GGUF)'],
            ['FP8', 'FP8 (8-bit Hopper/Ada)'],
            ['FP16', 'FP16 (16-bit Full Precision)']
          ],
          modelSizes: [
            [7, '7B Parameters (Qwen 2.5 7B)'],
            [14, '14B Parameters (Qwen 2.5 14B)'],
            [32, '32B Parameters (Qwen 2.5 32B)'],
            [70, '70B Parameters (Llama 3.3 70B)']
          ]
        },
        footer: 'Architected & Engineered by <strong>Mostafa Zaid</strong> — Senior Full-Stack & Enterprise AI Architect • <a href="https://mostafazaid.com/">Visit Main Website</a>'
      }
    };

    const AR_LABELS = {
      EXECUTED_SAFE: 'تم التنفيذ بأمان عبر طبقات الحماية الأربع ✅',
      BLOCKED_PROMPT_INJECTION: 'تم صد محاولة تلاعب بالأوامر 🛑',
      BLOCKED_AST_VIOLATION: 'تم صد مخالفة بنيوية في الاستعلام 🛑',
      BLOCKED_TABLE_FORBIDDEN: 'تم حظر الوصول لجدول محظور أمنياً 🛑',
      BLOCKED_CROSS_TENANT_ATTEMPT: 'تم صد محاولة اختراق شركة أخرى 🛑',
      BLOCKED_DB_AUTHORIZER: 'تم الحظر على مستوى نواة قاعدة البيانات 🛑',
      BLOCKED_TIMEOUT: 'تم إيقاف استعلام مستنزف للمعالج 🛑',
      COMPLETED_CONVERGED: 'اكتمل التحليل وتوافق الفريق ✅',
      HALTED_MAX_LOOPS_REACHED: 'توقف وقائي عند سقف الدورات المسموح 🛡️',
      HALTED_BUDGET_CEILING_REACHED: 'توقف وقائي عند سقف الميزانية 🛡️',
      PENDING_EXECUTIVE_HITL_APPROVAL: 'بانتظار اعتماد الإدارة المالية العليا ⏳',
      CREATED_KRAYIN_CRM_ORDER: 'تم إصدار أمر الشراء ومزامنة نظام العملاء ✅',
      IDEMPOTENT_REPLAY_RETURNED: 'تم منع التكرار وإرجاع الطلب المسجل مسبقاً 🔁',
      REJECTED_VENDOR_BLACKLISTED: 'مرفوض — المورد مدرج بالقائمة السوداء 🚫',
      REJECTED_UNAUTHORIZED_ROLE: 'مرفوض — صلاحية الوظيفة غير مخولة 🚫',
      REJECTED_INSUFFICIENT_STOCK: 'مرفوض — الرصيد بالمخزن غير كافٍ 🚫',
      REJECTED_BY_EXECUTIVE: 'تم رفض أمر الشراء من الإدارة المالية 🚫',
      PAUSED_AWAITING_SUBMIT_HITL: 'متوقف مؤقتاً بانتظار اعتماد الإرسال النهائي ⏳',
      SUBMITTED_AND_VERIFIED: 'تم الإرسال والتحقق من جدول البوابة ✅',
      ABORTED_BY_HUMAN: 'تم إلغاء التصريح وإغلاق المتصفح 🚫',
      BLOCKED_EGRESS_FIREWALL: 'تم حظر الرابط الخارجي بجدار الحماية 🛑'
    };

    const AR_COLS = {
      po_number: 'رقم أمر الشراء',
      invoice_number: 'رقم الفاتورة',
      vendor_name_ar: 'اسم المورد',
      vendor_name_en: 'اسم المورد',
      po_status: 'حالة الأمر',
      status: 'الحالة',
      currency: 'العملة',
      po_total: 'قيمة أمر الشراء',
      billed_total: 'المفوتر فعلياً',
      unbilled_variance: 'الرصيد المتبقي',
      subtotal: 'قبل الضريبة',
      vat_amount: 'الضريبة',
      total_amount: 'الإجمالي',
      issue_date: 'تاريخ الإصدار',
      due_date: 'تاريخ الاستحقاق',
      grand_total: 'الإجمالي الكلي',
      invoice_count: 'عدد الفواتير',
      sku: 'الرمز',
      name_ar: 'اسم الصنف',
      unit_price: 'سعر الوحدة',
      stock_qty: 'الرصيد',
      inventory_value: 'قيمة المخزون'
    };

    const AR_MKT_ACTIONS = {
      CAPTURE_STOCKOUT_OPPORTUNITY: 'اقتناص نفاد مخزون المنافس',
      MATCH_COMPETITOR_SELECTIVELY: 'مطابقة سعرية انتقائية',
      DEFEND_MARGIN_PREMIUM: 'رفع السعر لتعزيز الهامش',
      HOLD_OPTIMAL_POSITION: 'تثبيت السعر المثالي'
    };

    const { createApp, ref, computed, onMounted } = Vue;
    createApp({
      setup() {
        const lang = ref(initLang);
        const tenantId = ref('TENANT_KSA_01');
        const employeeId = ref('EMP-KSA-02');
        const VALID_TABS = new Set(['m13', 'm7', 'm8', 'm10', 'm12', 'm15']);
        const reqTab = new URLSearchParams(window.location.search).get('tab') || (window.location.hash ? window.location.hash.slice(1) : '');
        const activeTab = ref(VALID_TABS.has(reqTab) ? reqTab : 'm13');
        const runtimeInfo = ref(null);

        const genSelected = ref(0);
        const genPrompt = ref(COPY[initLang].m13.cards[0][0]);
        const genStatus = ref('');
        const genFeed = ref([]);

        const sqlSelected = ref(0);
        const sqlQuestion = ref(COPY[initLang].m7.cards[0][0]);
        const sqlLoading = ref(false);
        const sqlResult = ref(null);

        const rpaSelected = ref(0);
        const rpaLoading = ref(false);
        const rpaThread = ref(null);
        const rpaForm = ref({
          declaration_id: 'DEC-KSA-7710',
          po_number: 'PO-2026-1001',
          port: initLang === 'ar' ? 'ميناء جدة الإسلامي' : 'Jeddah Islamic Port',
          duty_amount: 1450,
          target_portal_url: ''
        });

        const mcpSelected = ref(0);
        const mcpResult = ref(null);
        const mcpManifest = ref(null);
        const mcpForm = ref({
          vendor_id: 'VND-KSA-101',
          requester_role: 'MANAGER',
          sku: 'SKU-NET-48P',
          quantity: 6,
          idempotency_key: 'idem-lab-hitl-2026'
        });

        const mktSelected = ref(0);
        const mktLoading = ref(false);
        const mktResult = ref(null);
        const mktForm = ref({
          max_supervisor_loops: 3,
          max_budget_usd: 0.05,
          force_deep_refinement: false,
          focus_query: COPY[initLang].m12.cards[0][5]
        });

        const sovResult = ref(null);
        const sovForm = ref({
          deployment_mode: 'AIR_GAPPED_STRICT',
          data_classification: 'REGULATED_CONFIDENTIAL_SOVEREIGN',
          model_params_billions: 7,
          quantization: 'INT4_AWQ',
          local_model_tag: 'qwen2.5:7b-instruct-q4_K_M',
          prompt: initLang === 'ar' ? 'لخّص أوامر الشراء والفواتير المتأخرة داخلياً بدون إرسال أي بيانات للسحابة' : 'Summarize approved POs and overdue invoices locally with zero cloud egress'
        });

        const t = computed(() => COPY[lang.value]);
        const activeIntro = computed(() => COPY[lang.value].intros[activeTab.value]);
        const runtimeConnected = computed(() => Boolean(runtimeInfo.value && (runtimeInfo.value.llm_connected || runtimeInfo.value.local_sovereign_live)));
        const enginePillLabel = computed(() => {
          if (!runtimeInfo.value) return '...';
          if (runtimeInfo.value.local_sovereign_live) return COPY[lang.value].engineLocal;
          if (runtimeInfo.value.llm_connected) return COPY[lang.value].engineLive;
          return COPY[lang.value].engineOffline;
        });

        const tenantVendors = computed(() => {
          if (tenantId.value === 'TENANT_UAE_02') {
            return [['VND-UAE-201', lang.value === 'ar' ? 'شركة دبي للبنية السحابية (معتمد)' : 'Dubai Cloud & Rack Infrastructure (Active)']];
          }
          return [
            ['VND-KSA-101', lang.value === 'ar' ? 'مؤسسة الرياض للتوريدات (معتمد)' : 'Riyadh Industrial Tech (Active)'],
            ['VND-KSA-102', lang.value === 'ar' ? 'شركة جدة للمعدات (معتمد)' : 'Jeddah Heavy Hardware (Active)'],
            ['VND-KSA-999', lang.value === 'ar' ? 'شركة الظل الوهمية (قائمة سوداء 🚫)' : 'Shadow Shell Logistics (Blacklisted 🚫)']
          ];
        });

        const tenantSkus = computed(() => {
          if (tenantId.value === 'TENANT_UAE_02') {
            return [['SKU-UAE-GPU8', lang.value === 'ar' ? 'هيكل خادم بطاقات رسومية (10,000 درهم)' : 'SKU-UAE-GPU8 — GPU Rack Chassis (10,000 AED)']];
          }
          return [
            ['SKU-NET-48P', lang.value === 'ar' ? 'سويتش شبكات 48 منفذ (4,500 ريال)' : 'SKU-NET-48P — 48-Port Switch (4,500 SAR)'],
            ['SKU-UPS-3KVA', lang.value === 'ar' ? 'وحدة طاقة احتياطية (3,000 ريال)' : 'SKU-UPS-3KVA — Smart UPS (3,000 SAR)'],
            ['SKU-CAB-CAT6A', lang.value === 'ar' ? 'كابلات شبكات محمية (1,000 ريال)' : 'SKU-CAB-CAT6A — Cable Roll (1,000 SAR)']
          ];
        });

        function apiPath(suffix) {
          const clean = suffix.replace(/^\/+/, '');
          const base = window.location.pathname.endsWith('/en/') ? '../' : './';
          return base + clean;
        }

        function fmtCur(cur) {
          if (lang.value === 'en') return cur || 'SAR';
          return cur === 'AED' ? 'درهم' : 'ريال';
        }

        function syncHtmlAttrs() {
          const root = document.getElementById('htmlRoot');
          root.lang = lang.value;
          root.dir = lang.value === 'ar' ? 'rtl' : 'ltr';
          document.title = COPY[lang.value].pageTitle;
        }

        function toggleLang() {
          const targetLang = lang.value === 'ar' ? 'en' : 'ar';
          const tabQuery = activeTab.value ? ('?tab=' + encodeURIComponent(activeTab.value)) : '';
          if (window.location.pathname.endsWith('/en') || window.location.pathname.endsWith('/en/')) {
            window.location.href = (targetLang === 'ar' ? './' : './en') + tabQuery;
          } else {
            window.location.href = (targetLang === 'en' ? './en' : './') + tabQuery;
          }
        }

        function switchTab(tabId) {
          activeTab.value = tabId;
          if (tabId === 'm7' && !sqlResult.value) runSqlQuery(null);
          if (tabId === 'm8' && !rpaThread.value) runRpaStage();
          if (tabId === 'm10' && !mcpResult.value) runMcpOrder();
          if (tabId === 'm12' && !mktResult.value) runMarketBrief();
          if (tabId === 'm15' && !sovResult.value) runSovereignRoute();
        }

        function onTenantSwitch() {
          if (tenantId.value === 'TENANT_UAE_02') {
            employeeId.value = 'EMP-UAE-01';
            rpaForm.value.po_number = 'PO-UAE-2001';
            rpaForm.value.port = lang.value === 'ar' ? 'ميناء جبل علي' : 'Jebel Ali Port';
            mcpForm.value.vendor_id = 'VND-UAE-201';
            mcpForm.value.sku = 'SKU-UAE-GPU8';
            mcpForm.value.quantity = 3;
          } else {
            employeeId.value = 'EMP-KSA-02';
            rpaForm.value.po_number = 'PO-2026-1001';
            rpaForm.value.port = lang.value === 'ar' ? 'ميناء جدة الإسلامي' : 'Jeddah Islamic Port';
            mcpForm.value.vendor_id = 'VND-KSA-101';
            mcpForm.value.sku = 'SKU-NET-48P';
            mcpForm.value.quantity = 6;
          }
          if (activeTab.value === 'm13') runGenStream(genPrompt.value);
          if (activeTab.value === 'm7') runSqlQuery(null);
          if (activeTab.value === 'm12') runMarketBrief();
          if (activeTab.value === 'm15') runSovereignRoute();
        }

        function localizeCardTitle(item) {
          if (lang.value === 'en') return item.title_en;
          return String(item.title_ar || '').replace('الـ ERP', 'النظام');
        }

        function localizeBadge(code) {
          if (lang.value === 'en') return String(code || '').replace(/_/g, ' ');
          return AR_LABELS[code] || 'تمت المعالجة ✅';
        }

        function visibleSqlCols(cols) {
          if (!cols) return [];
          if (lang.value === 'en') return cols.filter(c => c !== 'vendor_name_ar' && c !== 'name_ar');
          return cols.filter(c => c !== 'vendor_name_en' && c !== 'name_en');
        }

        function localizeCol(col) {
          if (lang.value === 'en') return col.replace(/_/g, ' ').toUpperCase();
          return AR_COLS[col] || col;
        }

        function localizeCell(col, val, cur) {
          if (val === null || val === undefined) return '-';
          if (lang.value === 'en') return val;
          if (col === 'currency') return fmtCur(val);
          if (col === 'status' || col === 'po_status') {
            const st = { APPROVED: 'معتمد', PAID: 'مدفوعة', OVERDUE: 'متأخرة السداد', FLAGGED: 'موقوفة' };
            return st[val] || val;
          }
          if (typeof val === 'number') return Number(val).toLocaleString();
          return val;
        }

        function localizeMarketAction(act) {
          if (lang.value === 'en') return String(act || '').replace(/_/g, ' ');
          return AR_MKT_ACTIONS[act] || act;
        }

        function localizeVendorId(vid) {
          if (lang.value === 'en') return vid;
          const m = { 'VND-KSA-101': 'مؤسسة الرياض للتوريدات', 'VND-KSA-102': 'شركة جدة للمعدات', 'VND-UAE-201': 'شركة دبي للبنية السحابية' };
          return m[vid] || vid;
        }

        function localizeSku(sku) {
          if (lang.value === 'en') return sku;
          const m = { 'SKU-NET-48P': 'سويتش شبكات 48 منفذ', 'SKU-UPS-3KVA': 'وحدة طاقة احتياطية', 'SKU-UAE-GPU8': 'هيكل خادم رسومي' };
          return m[sku] || sku;
        }

        function localizePort(p) {
          if (lang.value === 'en') return p;
          if (String(p).includes('Jebel')) return 'ميناء جبل علي';
          if (String(p).includes('Jeddah')) return 'ميناء جدة الإسلامي';
          if (String(p).includes('Dammam')) return 'ميناء الملك عبدالعزيز بالدمام';
          return p;
        }

        function localizeStreamLead(item) {
          if (lang.value === 'en') return item.leadText;
          if (item.component_name === 'FinancialDataTableCard') return 'تم تنفيذ الاستعلام المالي الآمن واسترجاع السجلات المعزولة بنجاح.';
          if (item.component_name === 'CompetitorVarianceMatrixCard') return 'أتمّ فريق الوكلاء المتعددين مقارنة أسعار السوق والمخزون واقتراح توصيات التسعير.';
          if (item.component_name === 'ProcurementApprovalCard') return 'تم تجهيز مسودة أمر الشراء؛ نظراً لتجاوز سقف 25,000 يمكنك الاعتماد أو تعديل الكمية مباشرة.';
          if (item.component_name === 'CustomsClearanceHITLCard') return 'تم ملء تصريح التخليص الجمركي داخل المتصفح المعزول والتقاط صورة المعاينة بانتظار اعتمادك.';
          return item.leadText;
        }

        function localizePoStatusMsg(props) {
          if (lang.value === 'en') return props.audit_message;
          if (props.decision_status === 'PENDING_EXECUTIVE_HITL_APPROVAL') return 'المبلغ يتجاوز السقف التلقائي (25,000) ويتطلب اعتماد المديرة المالية أو التنفيذي.';
          if (props.decision_status === 'CREATED_KRAYIN_CRM_ORDER') return 'تم اعتماد أمر الشراء وتسجيله في قاعدة البيانات ومزامنته مع نظام العملاء بنجاح.';
          if (props.decision_status === 'REJECTED_BY_EXECUTIVE') return 'تم رفض أمر الشراء من قبل الإدارة المالية.';
          return 'تم تحديث حالة الطلب بنجاح.';
        }

        function localizeSqlVerdict(v) {
          return localizeBadge(v);
        }

        function localizeSqlSummary(res) {
          if (lang.value === 'en') return res.executive_summary;
          if (res.verdict_status === 'EXECUTED_SAFE') {
            return `تم استرجاع ${res.row_count} سجل معزول بالكامل للشركة النشطة خلال ${res.processing_ms} مللي ثانية.`;
          }
          return 'أوقف جدار الحماية هذا الطلب فوراً لأن الاستعلام يخالف سياسات القراءة فقط وعزل الشركات.';
        }

        function localizeRpaSummary(th) {
          if (lang.value === 'en') return th.audit_summary;
          if (th.workflow_status === 'BLOCKED_EGRESS_FIREWALL') return 'أوقف جدار الحماية محاولة فتح رابط خارجي أو عنوان خادم داخلي قبل تشغيل المتصفح.';
          if (th.workflow_status === 'PAUSED_AWAITING_SUBMIT_HITL') return `تم ملء التصريح (${th.declaration_id}) والتقاط صورة المتصفح وتوقيف الإرسال بانتظار موافقتك.`;
          if (th.workflow_status === 'SUBMITTED_AND_VERIFIED') return `تم الإرسال النهائي والتحقق من ظهور التصريح (${th.declaration_id}) داخل جدول البوابة الرسمية.`;
          return 'تم إلغاء التصريح وإغلاق جلسة المتصفح المعزول بأمان.';
        }

        function localizeMcpMsg(res) {
          if (lang.value === 'en') return res.audit_message;
          const map = {
            PENDING_EXECUTIVE_HITL_APPROVAL: 'الإجمالي يتجاوز سقف المدير (25,000) وتم إيقافه لاعتماد الإدارة المالية.',
            CREATED_KRAYIN_CRM_ORDER: 'تم إنشاء أمر الشراء وخصم الرصيد من المخزون ومزامنة عرض السعر لنظام العملاء.',
            IDEMPOTENT_REPLAY_RETURNED: 'تم اكتشاف مفتاح منع التكرار وإرجاع الطلب السابق بدون أي خصم مزدوج.',
            REJECTED_VENDOR_BLACKLISTED: 'تم حظر الطلب فوراً لأن المورد مدرج في القائمة السوداء.',
            REJECTED_UNAUTHORIZED_ROLE: 'تم رفض الطلب لعدم امتلاك الموظف صلاحية إصدار أوامر شراء.',
            REJECTED_INSUFFICIENT_STOCK: 'الرصيد المتاح بالمخزن لا يكفي لتغطية الكمية المطلوبة.'
          };
          return map[res.decision_status] || res.audit_message;
        }

        function localizeMcpToolName(name) {
          if (lang.value === 'en') return name;
          const m = {
            ask_financial_analyst_sql: 'محلل الاستعلام المالي الآمن',
            check_sku_inventory_and_specs: 'فحص رصيد المخزون والمواصفات',
            evaluate_vendor_credit_and_po_capacity: 'تقييم أهلية المورد والائتمان',
            create_krayin_crm_purchase_order_draft: 'إصدار أمر شراء ومزامنة العملاء',
            list_tenant_support_tickets: 'استعراض تذاكر الدعم المعزولة'
          };
          return m[name] || name;
        }

        function localizeMcpToolDesc(name, desc) {
          if (lang.value === 'en') return desc;
          const m = {
            ask_financial_analyst_sql: 'يجيب على أسئلة الإدارة المالية عبر طبقات الحماية الأربع.',
            check_sku_inventory_and_specs: 'يتحقق من الكمية المتوفرة وسعر الوحدة بالكتالوج المعزول.',
            evaluate_vendor_credit_and_po_capacity: 'يفحص القائمة السوداء والرصيد الائتماني المتبقي للمورد.',
            create_krayin_crm_purchase_order_draft: 'ينشئ أمر الشراء مع فحص الصلاحيات ومنع التكرار واعتماد السقف المالي.',
            list_tenant_support_tickets: 'يعرض تذاكر الدعم الفني المفتوحة والطارئة للشركة فقط.'
          };
          return m[name] || desc;
        }

        function localizeSovRuntime(rt) {
          if (lang.value === 'en') return rt;
          const m = {
            OLLAMA_LOCAL_LIVE: 'خادم النماذج المحلي الحي',
            VLLM_LOCAL_LIVE: 'محرك المعالجة المحلي السريع',
            SOVEREIGN_ON_PREM_DETERMINISTIC: 'المحرك المحلي الحتمي المعزول',
            GEMINI_CLOUD_LIVE: 'سحابة جيميناي 3.5 فلاش الحية'
          };
          return m[rt] || rt;
        }

        async function fetchRuntime() {
          try {
            const [rtRes, mcpRes] = await Promise.all([
              fetch(apiPath('/api/v1/runtime/status')),
              fetch(apiPath('/api/v1/mcp/manifest'))
            ]);
            if (rtRes.ok) runtimeInfo.value = await rtRes.json();
            if (mcpRes.ok) mcpManifest.value = await mcpRes.json();
          } catch (_) {}
        }

        function pickGenScenario(idx) {
          genSelected.value = idx;
          genPrompt.value = COPY[lang.value].m13.cards[idx][0];
          runGenStream(genPrompt.value);
        }

        async function runGenStream(promptText) {
          genStatus.value = lang.value === 'ar' ? 'يتصل بقناة البث المباشر...' : 'Connecting to SSE stream...';
          let latestLead = '';
          const resp = await fetch(apiPath('/api/v1/genui/stream'), {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ tenant_id: tenantId.value, employee_id: employeeId.value, prompt: promptText, language: lang.value })
          });
          const reader = resp.body.getReader();
          const decoder = new TextDecoder();
          let buffer = '';
          while (true) {
            const { value, done } = await reader.read();
            if (done) break;
            buffer += decoder.decode(value, { stream: true });
            const frames = buffer.split('\n\n');
            buffer = frames.pop();
            for (const frame of frames) {
              const lines = frame.split('\n');
              let evType = '';
              let dataJson = '';
              for (const ln of lines) {
                if (ln.startsWith('event: ')) evType = ln.slice(7).trim();
                if (ln.startsWith('data: ')) dataJson = ln.slice(6).trim();
              }
              if (!dataJson) continue;
              const parsed = JSON.parse(dataJson);
              if (evType === 'agent_status') genStatus.value = parsed.message;
              else if (evType === 'text_delta') latestLead = parsed.text;
              else if (evType === 'ui_component') {
                parsed.leadText = latestLead;
                genFeed.value.unshift(parsed);
              } else if (evType === 'done') {
                genStatus.value = lang.value === 'ar' ? 'اكتمل البث اللحظي وتوليد البطاقة التفاعلية بنجاح.' : 'SSE stream completed — interactive Vue 3 card mounted.';
              }
            }
          }
        }

        async function triggerGenAction(cardItem, act) {
          genStatus.value = lang.value === 'ar' ? 'يرسل قرار الاعتماد ويزامن قاعدة البيانات...' : 'Sending shared-state action callback...';
          const body = Object.assign({}, act.payload_template, {
            tenant_id: tenantId.value,
            reviewer_employee_id: employeeId.value,
            callback_type: act.callback_type
          });
          const resp = await fetch(apiPath('/api/v1/genui/actions/callback'), {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(body)
          });
          if (!resp.ok) {
            const err = await resp.json();
            genStatus.value = lang.value === 'ar' ? '🚫 حظر صلاحيات: لا يملك الموظف العادي صلاحية الاعتماد المالي.' : '🚫 RBAC Denied: ' + (err.detail || resp.statusText);
            return;
          }
          const updated = await resp.json();
          const idx = genFeed.value.findIndex(x => x.component_id === cardItem.component_id);
          if (idx !== -1) {
            updated.updated_component.leadText = updated.audit_message;
            genFeed.value[idx] = updated.updated_component;
          }
          genStatus.value = lang.value === 'ar' ? '✅ تم تنفيذ القرار وتحديث السجل بنجاح.' : updated.audit_message;
        }

        function pickSqlScenario(idx) {
          sqlSelected.value = idx;
          const c = COPY[lang.value].m7.cards[idx];
          sqlQuestion.value = c[0];
          runSqlQuery(c[1]);
        }

        async function runSqlQuery(overrideSql) {
          sqlLoading.value = true;
          const resp = await fetch(apiPath('/api/v1/analytics/sql-query'), {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              tenant_id: tenantId.value,
              question: sqlQuestion.value,
              candidate_sql_override: overrideSql || null
            })
          });
          sqlResult.value = await resp.json();
          sqlLoading.value = false;
        }

        function pickRpaScenario(idx) {
          rpaSelected.value = idx;
          const c = COPY[lang.value].m8.cards[idx];
          rpaForm.value.declaration_id = c[2];
          rpaForm.value.po_number = tenantId.value === 'TENANT_UAE_02' ? 'PO-UAE-2001' : c[3];
          rpaForm.value.port = c[4];
          rpaForm.value.duty_amount = c[5];
          rpaForm.value.target_portal_url = c[6];
          runRpaStage();
        }

        async function runRpaStage() {
          rpaLoading.value = true;
          const resp = await fetch(apiPath('/api/v1/rpa/customs/stage'), {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              tenant_id: tenantId.value,
              declaration_id: rpaForm.value.declaration_id,
              po_number: rpaForm.value.po_number,
              port: rpaForm.value.port,
              duty_amount: rpaForm.value.duty_amount,
              submitted_by: 'EMP-KSA-01',
              target_portal_url: rpaForm.value.target_portal_url ? rpaForm.value.target_portal_url : null
            })
          });
          rpaThread.value = await resp.json();
          rpaLoading.value = false;
        }

        async function decideRpa(decision) {
          if (!rpaThread.value) return;
          const resp = await fetch(apiPath(`/api/v1/rpa/customs/threads/${rpaThread.value.thread_id}/decide`), {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              tenant_id: tenantId.value,
              reviewer_employee_id: employeeId.value,
              decision: decision
            })
          });
          if (!resp.ok) {
            const err = await resp.json();
            alert(lang.value === 'ar' ? 'حظر صلاحيات: يجب أن يكون المعتمد مديراً أو مديراً مالياً.' : (err.detail || 'Forbidden'));
            return;
          }
          rpaThread.value = await resp.json();
        }

        function pickMcpScenario(idx) {
          mcpSelected.value = idx;
          const c = COPY[lang.value].m10.cards[idx];
          mcpForm.value.vendor_id = c[2];
          mcpForm.value.requester_role = c[3];
          mcpForm.value.sku = c[4];
          mcpForm.value.quantity = c[5];
          mcpForm.value.idempotency_key = c[6];
          runMcpOrder();
        }

        async function runMcpOrder() {
          const resp = await fetch(apiPath('/api/v1/mcp/orders/draft'), {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              tenant_id: tenantId.value,
              vendor_id: mcpForm.value.vendor_id,
              requester_role: mcpForm.value.requester_role,
              idempotency_key: mcpForm.value.idempotency_key,
              items: [{ sku: mcpForm.value.sku, quantity: mcpForm.value.quantity }],
              notes: 'Live Lab Test'
            })
          });
          mcpResult.value = await resp.json();
        }

        function pickMktScenario(idx) {
          mktSelected.value = idx;
          const c = COPY[lang.value].m12.cards[idx];
          mktForm.value.max_supervisor_loops = c[2];
          mktForm.value.max_budget_usd = c[3];
          mktForm.value.force_deep_refinement = c[4];
          mktForm.value.focus_query = c[5];
          runMarketBrief();
        }

        async function runMarketBrief() {
          mktLoading.value = true;
          const resp = await fetch(apiPath('/api/v1/market-intel/brief'), {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              tenant_id: tenantId.value,
              focus_query: mktForm.value.focus_query,
              max_supervisor_loops: mktForm.value.max_supervisor_loops,
              max_budget_usd: mktForm.value.max_budget_usd,
              force_deep_refinement: mktForm.value.force_deep_refinement,
              language: lang.value
            })
          });
          mktResult.value = await resp.json();
          mktLoading.value = false;
        }

        async function calcVramOnly() {
          await runSovereignRoute();
        }

        async function runSovereignRoute() {
          const resp = await fetch(apiPath('/api/v1/sovereign/route'), {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              tenant_id: tenantId.value,
              prompt: sovForm.value.prompt,
              deployment_mode: sovForm.value.deployment_mode,
              data_classification: sovForm.value.data_classification,
              model_params_billions: sovForm.value.model_params_billions,
              quantization: sovForm.value.quantization,
              local_model_tag: sovForm.value.local_model_tag,
              language: lang.value
            })
          });
          sovResult.value = await resp.json();
        }

        onMounted(async () => {
          syncHtmlAttrs();
          await fetchRuntime();
          if (activeTab.value === 'm13') {
            await runGenStream(genPrompt.value);
          } else {
            switchTab(activeTab.value);
          }
        });

        return {
          lang, tenantId, employeeId, activeTab, t, activeIntro, runtimeConnected, enginePillLabel,
          tenantVendors, tenantSkus, apiPath, fmtCur, toggleLang, switchTab, onTenantSwitch,
          genSelected, genPrompt, genStatus, genFeed, pickGenScenario, runGenStream, triggerGenAction,
          sqlSelected, sqlQuestion, sqlLoading, sqlResult, pickSqlScenario, runSqlQuery,
          rpaSelected, rpaLoading, rpaThread, rpaForm, pickRpaScenario, runRpaStage, decideRpa,
          mcpSelected, mcpResult, mcpManifest, mcpForm, pickMcpScenario, runMcpOrder,
          mktSelected, mktLoading, mktResult, mktForm, pickMktScenario, runMarketBrief,
          sovResult, sovForm, calcVramOnly, runSovereignRoute,
          localizeCardTitle, localizeBadge, visibleSqlCols, localizeCol, localizeCell, localizeMarketAction,
          localizeVendorId, localizeSku, localizePort, localizeStreamLead, localizePoStatusMsg,
          localizeSqlVerdict, localizeSqlSummary, localizeRpaSummary, localizeMcpMsg,
          localizeMcpToolName, localizeMcpToolDesc, localizeSovRuntime
        };
      }
    }).mount('#genui-vue-root');
