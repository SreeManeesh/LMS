import frappe
from lms.lms.utils import get_lesson, get_course_outline

def run():
    print("Testing get_course_outline in data-privacy-basics...")
    outline = get_course_outline("data-privacy-basics")
    for ch in outline:
        print("Chapter:", ch.get("title"))
        for l in ch.get("lessons", []):
            print(f"  Lesson: {l.get('number')} - {l.get('title')} (parent: {l.get('parent_lesson')})")
    print("Testing get_lesson in data-privacy-basics...")
    try:
        lesson = get_lesson("data-privacy-basics", "1", "2")
        print("data-privacy-basics 1-2:", lesson.get("title"), "| Body:", lesson.get("body"), "| Content:", bool(lesson.get("content")))
    except Exception as e:
        print("data-privacy-basics error:", e)

    print("\nTesting get_lesson in a-guide-to-frappe-learning...")
    try:
        # Chapter 1 in guide has multiple lessons
        for l_idx in range(1, 10):
            try:
                lesson = get_lesson("a-guide-to-frappe-learning", "1", str(l_idx))
                print(f"  Guide 1-{l_idx}: {lesson.get('title')} (Doc: {lesson.get('name')})")
            except Exception:
                pass
    except Exception as e:
        print("guide error:", e)
