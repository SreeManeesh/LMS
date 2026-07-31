<template>
	<div class="w-full px-5 pt-4 pb-14 sm:px-8 lg:px-10">
		<div class="mx-auto w-full max-w-6xl">
			<div class="flex items-center justify-between gap-4">
				<BackButton />
			</div>

			<div class="mt-6">
				<h1 class="text-3xl font-bold leading-tight text-ink-gray-9">
					{{ __('User Guide') }}
				</h1>
				<p class="mt-2 text-[15px] leading-6 text-ink-gray-6">
					{{
						__(
							'Step-by-step instructions for creating and managing everything on this LMS'
						)
					}}
				</p>
			</div>

			<section
				v-for="section in sections"
				:key="section.title"
				class="mt-8 rounded-lg border border-outline-gray-2 bg-surface-base shadow-sm"
			>
				<header class="flex items-center gap-3 border-b border-outline-gray-1 px-5 py-4">
					<span
						class="grid size-9 shrink-0 place-items-center rounded-lg bg-surface-green-1 text-[#16A34A]"
					>
						<component :is="section.icon" class="size-[18px] stroke-1.5" />
					</span>
					<div class="min-w-0">
						<h2 class="text-[15px] font-semibold leading-5 text-ink-gray-9">
							{{ __(section.title) }}
						</h2>
						<p class="mt-0.5 text-[13px] leading-4 text-ink-gray-6">
							{{ __(section.subtitle) }}
						</p>
					</div>
				</header>

				<div class="px-5 py-4">
					<ol class="space-y-3.5">
						<li
							v-for="(step, index) in section.steps"
							:key="index"
							class="flex gap-3"
						>
							<span
								class="mt-0.5 grid size-6 shrink-0 place-items-center rounded-full bg-surface-green-1 text-xs font-semibold text-[#16A34A]"
							>
								{{ index + 1 }}
							</span>
							<p class="text-[13.5px] leading-5 text-ink-gray-8">
								{{ __(step) }}
							</p>
						</li>
					</ol>

					<div
						v-if="section.tip"
						class="mt-4 flex items-start gap-2.5 rounded-md border border-surface-amber-2 bg-surface-amber-1 px-3.5 py-2.5"
					>
						<Lightbulb class="mt-0.5 size-4 shrink-0 text-ink-amber-8" />
						<p class="text-[13px] leading-5 text-ink-gray-8">
							{{ __(section.tip) }}
						</p>
					</div>
				</div>
			</section>
		</div>
	</div>
</template>

<script setup lang="ts">
import {
	BookOpen,
	CircleHelp,
	FolderOpen,
	Lightbulb,
	Pencil,
	Route,
	Sparkles,
	Users,
} from 'lucide-vue-next'
import { usePageMeta } from 'frappe-ui'
import BackButton from '@/components/BackButton.vue'

interface GuideSection {
	title: string
	subtitle: string
	icon: typeof BookOpen
	steps: string[]
	tip?: string
}

const sections: GuideSection[] = [
	{
		title: 'Getting Started',
		subtitle: 'Roles and permissions you need to know',
		icon: Sparkles,
		steps: [
			'Log in with an Administrator or Moderator account to create and manage content.',
			'Moderators can manage everything: courses, batches, programs, quizzes, assignments and settings.',
			'Course Creators can build and publish courses, lessons, quizzes and assignments.',
			'Batch Evaluators can run batches and grade assignment submissions.',
			'LMS Student is the default learner role; every user gets it automatically.',
		],
		tip: 'The Book page is your hub — every section below is one click away from its cards.',
	},
	{
		title: 'Create a Course',
		subtitle: 'Courses hold chapters and lessons',
		icon: BookOpen,
		steps: [
			'Go to Courses from the Book page and click the "New Course" button.',
			'Fill in the Title, Short Introduction and Description (rich text supported).',
			'Add a Category, tags, a cover image and optionally an intro video link.',
			'Add instructors under the Instructors table (user email addresses).',
			'Turn on "Published" to make the course live — it is instantly visible to students.',
		],
		tip: 'A published course can still be edited anytime; changes are saved immediately.',
	},
	{
		title: 'Add Chapters and Lessons',
		subtitle: 'Structure the content inside a course',
		icon: FolderOpen,
		steps: [
			'Open the course and click "Add Chapter" — give it a title like "Introduction".',
			'Inside the chapter, click "Add Lesson" and give the lesson a title.',
			'Write the lesson content with the block editor: text, headings, images, videos, code and PDFs.',
			'Embed a quiz with the Quiz block (or the {{ Quiz("name") }} macro) to test understanding.',
			'Embed an assignment with the Assignment block (or the {{ Assignment("name") }} macro).',
			'Save the lesson — students see per-lesson progress in their course view.',
		],
		tip: 'Chapters keep lessons organised; reorder them by dragging after you have a few.',
	},
	{
		title: 'Create a Program',
		subtitle: 'Group courses into a learning path',
		icon: Route,
		steps: [
			'Go to Programs from the Book page and click "New Program".',
			'Give the program a title and turn on "Published".',
			'Add courses in the order learners should take them under the Courses table.',
			'Optionally enable "Enforce Course Order" so students must finish one course before the next.',
			'Save — members of the program see the full path with per-course progress.',
		],
		tip: 'Programs are a great way to bundle certifications and core courses into a single journey.',
	},
	{
		title: 'Create a Batch',
		subtitle: 'Run cohort-based classes with schedules',
		icon: Users,
		steps: [
			'Go to Batches from the Book page and click "New Batch".',
			'Fill in the title, description, batch details, start/end dates and daily class timings.',
			'Pick a timezone and set the seat count, medium and category.',
			'Add the courses this batch covers and assign instructors (and optional evaluators) per course.',
			'Turn on "Allow Self Enrollment" or add students manually via batch enrollment.',
			'Publish the batch — enrolled students are automatically enrolled in all its courses.',
		],
		tip: 'Evaluation and certification can be enabled per batch from its settings tab.',
	},
	{
		title: 'Create a Quiz',
		subtitle: 'Assess learners with questions',
		icon: CircleHelp,
		steps: [
			'Go to Quizzes from the Book page and click "New Quiz".',
			'Give it a title and set the passing percentage — total marks are computed automatically.',
			'Add questions: Choices (two or more options, at least one correct), User Input or Open Ended.',
			'Assign marks to each question and save.',
			'Embed the quiz in a lesson (Quiz block or macro) to make it part of a course.',
		],
		tip: 'Open Ended quizzes can be shown with or without answers; choices quizzes are auto-graded.',
	},
	{
		title: 'Create an Assignment',
		subtitle: 'Collect and grade learner work',
		icon: Pencil,
		steps: [
			'Go to Assignments from the Book page and click "New Assignment".',
			'Give it a title, write the question/instructions and pick a submission type: Document, PDF, URL, Image or Text.',
			'Optionally link it to a course and decide whether to show a model answer.',
			'Save, then embed the assignment in a lesson (Assignment block or macro).',
			'Submissions arrive under the assignment; open each one to grade it, add comments and mark it graded.',
		],
		tip: 'Students can resubmit before grading; the evaluator role sees the grading panel.',
	},
]

usePageMeta(() => {
	return {
		title: __('User Guide'),
	}
})
</script>
