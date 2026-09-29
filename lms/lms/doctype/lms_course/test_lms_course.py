# Copyright (c) 2021, FOSS United and Contributors
# See license.txt

import frappe

from lms.lms.api import delete_course
from lms.lms.test_helpers import BaseTestUtils


class TestLMSCourse(BaseTestUtils):
	def setUp(self):
		super().setUp()
		self.instructor = self._create_user(
			"frappe@example.com", "Frappe", "Admin", ["Moderator", "Course Creator"]
		)

	def test_new_course(self):
		course_name = f"Test Course {frappe.generate_hash()}"

		course = self._create_course(course_name)

		self.assertEqual(course.title, course_name)
		self.assertTrue(frappe.db.exists("LMS Course", course.name))

	def test_video_link_stored_as_entered(self):
		course = self._create_course(f"Test Course {frappe.generate_hash()}")

		# video_link is stored verbatim — no stripping. The frontend normalizes
		# both full URLs and uploaded file paths for rendering.
		for link in (
			"https://www.youtube.com/watch?v=dQw4w9WgXcQ",
			"https://www.youtube.com/embed/-LPmw2Znl2c",
			"https://youtu.be/dQw4w9WgXcQ",
			"/files/VID-20200313-WA0046.mp4",
			"/private/files/intro.mp4",
		):
			course.video_link = link
			course.save()
			self.assertEqual(course.video_link, link)

	def test_course_type_switches_freely_between_all_three_states(self):
		"""Every course — however it was created — must be able to move between
		Free, Paid and Featured. `course_type` is the source of truth and the
		legacy `paid_course` flag is derived from it on every save, so switching
		has to be written to `course_type` to stick."""
		course = self._create_course(f"Test Course {frappe.generate_hash()}")

		for course_type in ("Paid", "Featured", "Free", "Featured", "Paid", "Free"):
			course.reload()
			course.course_type = course_type
			course.paid_course = 1 if course_type == "Paid" else 0
			if course_type != "Free":
				# Both charging types read the same amount; the form requires it.
				course.course_price = 499
				course.currency = "INR"
			course.save()

			stored = frappe.db.get_value(
				"LMS Course", course.name, ["course_type", "paid_course"], as_dict=True
			)
			self.assertEqual(stored.course_type, course_type)
			self.assertEqual(stored.paid_course, 1 if course_type == "Paid" else 0)

	def test_course_type_switch_works_for_an_upcoming_course(self):
		"""`upcoming` gates enrollment, not pricing, so a not-yet-open course
		must be switchable just like a published one."""
		course = self._create_course(f"Test Course {frappe.generate_hash()}")
		course.upcoming = 1
		course.save()

		course.reload()
		course.course_type = "Featured"
		course.course_price = 499
		course.currency = "INR"
		course.save()

		stored = frappe.db.get_value(
			"LMS Course", course.name, ["course_type", "upcoming"], as_dict=True
		)
		self.assertEqual(stored.course_type, "Featured")
		self.assertEqual(stored.upcoming, 1)

	def test_charging_course_types_require_an_amount(self):
		"""Paid charges at enrollment and Featured charges at the upgrade step;
		both build their payment link from course_price/currency, so neither may
		be saved without one. Featured used to slip through with no amount and
		then advertised an upgrade price of 0."""
		course = self._create_course(f"Test Course {frappe.generate_hash()}")

		for course_type in ("Paid", "Featured"):
			course.reload()
			course.course_type = course_type
			course.paid_course = 1 if course_type == "Paid" else 0
			course.course_price = 0
			course.currency = None
			self.assertRaises(frappe.ValidationError, course.save)

			# A free course has no such requirement, and must not be blocked.
			course.reload()
			course.course_type = "Free"
			course.course_price = 0
			course.currency = None
			course.save()
			self.assertEqual(
				frappe.db.get_value("LMS Course", course.name, "course_type"), "Free"
			)

	def test_unknown_course_type_falls_back_to_free(self):
		"""A course saved with a blank or unrecognised type must not be left in a
		state that disagrees with the derived `paid_course` flag."""
		course = self._create_course(f"Test Course {frappe.generate_hash()}")
		course.reload()
		course.course_type = ""
		course.save()

		self.assertEqual(frappe.db.get_value("LMS Course", course.name, "course_type"), "Free")
		self.assertFalse(frappe.db.get_value("LMS Course", course.name, "paid_course"))

	def test_delete_course(self):
		course = self._create_course(f"Test Course {frappe.generate_hash()}")
		chapter = self._create_chapter(f"Test Chapter {frappe.generate_hash()}", course.name)
		lesson = self._create_lesson(f"Test Lesson {frappe.generate_hash()}", chapter.name, course.name)

		lesson_ref = self._create_lesson_reference(chapter.name, lesson.name)
		chapter_ref = self._create_chapter_reference(course.name, chapter.name)

		user_email = f"test_{frappe.generate_hash()}@example.com"
		self._create_user(user_email, "Test", "Member", ["LMS Student"])
		enrollment = self._create_enrollment(user_email, course.name)
		progress = self._create_progress(user_email, course.name, lesson.name)

		delete_course(course.name)

		self.assertFalse(frappe.db.exists("LMS Course", course.name))
		self.assertFalse(frappe.db.exists("Course Chapter", chapter.name))
		self.assertFalse(frappe.db.exists("Course Lesson", lesson.name))
		self.assertFalse(frappe.db.exists("LMS Enrollment", enrollment.name))
		self.assertFalse(frappe.db.exists("LMS Course Progress", {"course": course.name}))
		self.assertFalse(frappe.db.exists("Chapter Reference", {"parent": course.name}))
		self.assertFalse(frappe.db.exists("Lesson Reference", {"parent": chapter.name}))

		# remove from cleanup_items list since delete_course already deleted them
		self.cleanup_items.remove(("LMS Course", course.name))
		self.cleanup_items.remove(("LMS Enrollment", enrollment.name))
		self.cleanup_items.remove(("LMS Course Progress", progress.name))
		self.cleanup_items.remove(("Chapter Reference", chapter_ref.name))
		self.cleanup_items.remove(("Lesson Reference", lesson_ref.name))
		self.cleanup_items.remove(("Course Chapter", chapter.name))
		self.cleanup_items.remove(("Course Lesson", lesson.name))
