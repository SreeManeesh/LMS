import frappe

def run():
    print("Fixing course and chapter links...")

    interactive_body = '{{ Interactive("/assets/lms/frontend/modules/unit_1_5_4_banking.html") }}'

    # =========================================================================
    # 1. FIX 'data-privacy-basics'
    # =========================================================================
    dp_course = frappe.get_doc("LMS Course", "data-privacy-basics")
    
    # Ensure Chapter 1 is in dp_course.chapters
    dp_chapter = frappe.get_doc("Course Chapter", "0062 Fundamentals of Privacy")
    dp_chapter.course = dp_course.name
    dp_chapter.title = "1. Fundamentals of Privacy"
    dp_chapter.save(ignore_permissions=True)

    # Re-link in course.chapters
    dp_course = frappe.get_doc("LMS Course", "data-privacy-basics")
    dp_course.chapters = []
    dp_course.append("chapters", {"chapter": dp_chapter.name})
    dp_course.published = 1
    dp_course.save(ignore_permissions=True)
    frappe.db.commit()
    print("Linked chapter to data-privacy-basics")

    # Parent lesson: 1.5 Privacy in Everyday Life
    p_lesson = frappe.get_doc("Course Lesson", "0063 1.5 Privacy in Everyday Life")
    p_lesson.course = dp_course.name
    p_lesson.chapter = dp_chapter.name
    p_lesson.parent_lesson = None
    p_lesson.title = "1.5 Privacy in Everyday Life"
    p_lesson.include_in_preview = 1
    p_lesson.body = "Overview of data privacy across banking, digital payments, healthcare and education."
    p_lesson.content = None
    p_lesson.save(ignore_permissions=True)

    # Unit lesson: 1.5.4 Banking & Digital Payments
    u_lesson = frappe.get_doc("Course Lesson", "0064 1.5.4 Banking & Digital Payments")
    u_lesson.course = dp_course.name
    u_lesson.chapter = dp_chapter.name
    u_lesson.parent_lesson = p_lesson.name
    u_lesson.title = "1.5.4 Banking & Digital Payments"
    u_lesson.include_in_preview = 1
    u_lesson.body = interactive_body
    u_lesson.content = None
    u_lesson.save(ignore_permissions=True)

    # Attach lessons to chapter
    dp_chapter.lessons = []
    dp_chapter.append("lessons", {"lesson": p_lesson.name})
    dp_chapter.append("lessons", {"lesson": u_lesson.name})
    dp_chapter.save(ignore_permissions=True)
    frappe.db.commit()
    print("data-privacy-basics fully wired!")

    # =========================================================================
    # 2. ALSO WIRE INTO 'a-guide-to-frappe-learning'
    # =========================================================================
    guide_course = frappe.get_doc("LMS Course", "a-guide-to-frappe-learning")
    guide_ch = frappe.get_doc("Course Chapter", "0017 Introduction")

    # Check or create Lesson 1.5 in guide
    guide_p_lesson_name = frappe.db.get_value("Course Lesson", {"course": guide_course.name, "title": "1.5 Privacy in Everyday Life"}, "name")
    if not guide_p_lesson_name:
        guide_p = frappe.get_doc({
            "doctype": "Course Lesson",
            "title": "1.5 Privacy in Everyday Life",
            "course": guide_course.name,
            "chapter": guide_ch.name,
            "include_in_preview": 1,
            "body": "Overview of data privacy in everyday life.",
            "content": None
        })
        guide_p.insert(ignore_permissions=True)
        guide_p_lesson_name = guide_p.name

    # Check or update Unit 1.5.4 in guide
    guide_u_lesson = frappe.get_doc("Course Lesson", "0065 1.5.4 Banking & Digital Payments")
    guide_u_lesson.course = guide_course.name
    guide_u_lesson.chapter = guide_ch.name
    guide_u_lesson.parent_lesson = guide_p_lesson_name
    guide_u_lesson.title = "1.5.4 Banking & Digital Payments"
    guide_u_lesson.include_in_preview = 1
    guide_u_lesson.body = interactive_body
    guide_u_lesson.content = None
    guide_u_lesson.save(ignore_permissions=True)

    # Ensure guide_ch lessons has both guide_p and guide_u
    existing_refs = [r.lesson for r in guide_ch.lessons]
    if guide_p_lesson_name not in existing_refs:
        guide_ch.append("lessons", {"lesson": guide_p_lesson_name})
    if guide_u_lesson.name not in existing_refs:
        guide_ch.append("lessons", {"lesson": guide_u_lesson.name})
    guide_ch.save(ignore_permissions=True)

    frappe.db.commit()
    print("a-guide-to-frappe-learning fully wired!")
