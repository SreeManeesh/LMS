<template>
	<header
		class="sticky top-0 z-10 flex items-center justify-between border-b bg-surface-base px-3 py-2.5 sm:px-5"
	>
		<div class="flex items-center gap-x-2">
			<BackButton />
			<Breadcrumbs :items="breadcrumbs" />
		</div>
				<div v-if="!readOnlyMode" class="flex items-center gap-x-2">
			<Badge v-if="formIsDirty" theme="orange">
				{{ __('Not Saved') }}
			</Badge>
			<Tooltip
				v-if="!formIsDirty"
				:text="__('No changes to save')"
				:hoverDelay="0.1"
			>
				<Button variant="solid" :disabled="true">
					{{ __('Save') }}
				</Button>
			</Tooltip>
			<ShortcutTooltip v-else :label="__('Save')" combo="Mod+S">
				<Button variant="solid" @click="submitQuiz()">
					{{ __('Save') }}
				</Button>
			</ShortcutTooltip>
			<router-link
				v-if="quizDoc?.name"
				:to="{
					name: 'QuizPage',
					params: {
						quizID: quizDoc.name,
					},
				}"
			>
				<Button variant="outline">
					<template #prefix>
						<span class="lucide-list-checks size-4" />
					</template>
					{{ __('Test Quiz') }}
				</Button>
			</router-link>
			<router-link
				v-if="quizDoc?.name"
				:to="{
					name: 'QuizSubmissionList',
					params: {
						quizID: quizDoc.name,
					},
				}"
			>
				<Button variant="outline">
					<template #prefix>
						<span class="lucide-clipboard-list size-4" />
					</template>
					{{ __('Check Submissions') }}
				</Button>
			</router-link>
			<Tooltip v-if="quizDoc?.name" :text="__('Delete quiz')">
				<Button
					icon="lucide-trash-2"
					:label="__('Delete quiz')"
					theme="red"
					variant="outline"
					@click="deleteQuiz"
				/>
			</Tooltip>
		</div>
	</header>
	<div
		v-if="quizLoading && !quizDoc"
		class="flex items-center justify-center py-20"
	>
		<LoadingIndicator class="size-5 text-ink-gray-5" />
	</div>
	<div
		v-else-if="quizDoc"
		class="grid min-h-0 flex-1 grid-cols-[7fr,3fr]"
	>
		<!-- LEFT: Questions -->
		<div class="flex min-h-0 flex-col">
			<div class="flex items-center justify-between px-5 pt-5 mb-4">
				<h2 class="text-lg-semibold text-ink-gray-9">
					{{ __('Questions') }}
				</h2>
				<div v-if="!readOnlyMode && !isNewQuiz" class="flex items-center gap-2">
					<Button @click="openQuestionModal()">
						<template #prefix>
							<span class="lucide-plus size-4" />
						</template>
						{{ __('New Question') }}
					</Button>
					<Button variant="outline" @click="openQuestionImportModal()">
						<template #prefix>
							<span class="lucide-upload size-4" />
						</template>
						{{ __('Upload .txt') }}
					</Button>
				</div>
			</div>
			<div
				v-if="isNewQuiz"
				class="flex-1 px-5 pb-5 text-sm text-ink-gray-5"
			>
				{{ __('Save the quiz first, then add questions to it.') }}
			</div>
			<template v-else>
			<ListView
				v-if="questions.length"
				class="flex-1 overflow-y-auto px-5"
				:columns="questionColumns"
				:rows="questions"
				row-key="name"
				:options="{
					showTooltip: false,
				}"
			>
				<ListHeader
					class="mb-2 grid items-center gap-x-4 rounded bg-surface-gray-2 p-2"
				>
					<ListHeaderItem
						:item="item"
						v-for="item in questionColumns"
						:key="item.key"
					/>
				</ListHeader>
				<ListRows>
					<ListRow
						:row="row"
						v-slot="{ idx, column, item }"
						v-for="row in questions"
						:key="row.name"
						@click="openQuestionModal(row)"
						class="cursor-pointer"
					>
						<ListRowItem :item="item">
							<div
								v-if="column.key == 'question_detail'"
								class="text-xs truncate h-4"
								v-html="sanitizeRichHTML(item)"
							></div>
							<div v-else class="text-xs">
								{{ item }}
							</div>
						</ListRowItem>
					</ListRow>
				</ListRows>
				<ListSelectBanner>
					<template #actions="{ unselectAll, selections }">
						<div class="flex gap-2">
							<Button
								variant="ghost"
								:label="__('Delete')"
								@click="deleteQuestions(selections, unselectAll)"
							>
								<span class="lucide-trash-2 size-4" />
							</Button>
						</div>
					</template>
				</ListSelectBanner>
			</ListView>
			<EmptyStateLayout
				v-else
				class="flex-1"
				name="Questions"
				:title="__('No questions added yet')"
				:description="__('Add a question to get started.')"
				icon="lucide-circle-help"
			/>
			<ListFooter
				v-model="pageLength"
				class="border-t px-3 py-2 sm:px-5"
				:options="{
					rowCount: questions.length,
					totalCount: questions.length,
				}"
			>
				<template #right>
					<div class="flex items-center gap-1 text-base text-ink-gray-5">
						<div>{{ questions.length }}</div>
						<div>{{ __('of') }}</div>
						<div>{{ questions.length }}</div>
					</div>
				</template>
			</ListFooter>
			</template>
		</div>

		<!-- RIGHT: Details + Settings -->
		<div class="space-y-8 overflow-y-auto border-l p-5">
			<div class="space-y-5">
				<h2 class="text-ink-gray-9 font-semibold">{{ __('Details') }}</h2>
				<FormControl
					v-model="quizDoc.title"
					:label="__('Title')"
					variant="outline"
					:required="true"
					autofocus
				/>
				<FormControl
					type="number"
					v-model="quizDoc.max_attempts"
					:label="__('Maximum Attempts')"
					variant="outline"
				/>
				<FormControl
					type="number"
					v-model="quizDoc.duration"
					:label="__('Duration (in minutes)')"
					variant="outline"
				/>
				<FormControl
					v-model="quizDoc.total_marks"
					variant="outline"
					disabled
				>
					<template #label>
						<div class="flex items-center gap-1.5">
							<span>{{ __('Total Marks') }}</span>
							<Tooltip
								:text="
									__(`Auto-filled based on the sum of all questions' marks.`)
								"
							>
								<span
									class="lucide-help-circle size-4 shrink-0 text-ink-gray-5"
								/>
							</Tooltip>
						</div>
					</template>
				</FormControl>
				<FormControl
					v-model="quizDoc.passing_percentage"
					:label="__('Passing Percentage')"
					variant="outline"
					:required="true"
				/>
			</div>
			<div class="space-y-5">
				<h2 class="text-ink-gray-9 font-semibold">{{ __('Settings') }}</h2>
				<BooleanSwitch
					v-model="quizDoc.show_answers"
					size="sm"
					:label="__('Show Answers')"
					:description="
						__('Display correct answers after each question is attempted.')
					"
				/>
				<BooleanSwitch
					v-model="quizDoc.show_submission_history"
					size="sm"
					:label="__('Show Submission History')"
					:description="__('Allow users to view their past quiz attempts.')"
				/>
				<BooleanSwitch
					v-model="quizDoc.shuffle_questions"
					size="sm"
					:label="__('Shuffle Questions')"
					:description="
						__('Randomize the order of questions for each attempt.')
					"
				/>
				<FormControl
					v-if="quizDoc.shuffle_questions"
					v-model="quizDoc.limit_questions_to"
					:label="__('Limit Questions To')"
					variant="outline"
				/>
				<BooleanSwitch
					v-model="quizDoc.enable_negative_marking"
					size="sm"
					:label="__('Enable Negative Marking')"
					:description="__('Deduct marks for incorrect answers.')"
				/>
				<FormControl
					v-if="quizDoc.enable_negative_marking"
					v-model="quizDoc.marks_to_cut"
					:label="__('Marks to Deduct')"
					variant="outline"
				/>
			</div>
			<div class="space-y-5">
				<h2 class="text-ink-gray-9 font-semibold">{{ __('Schedule') }}</h2>
				<FormControl
					v-model="quizDoc.scheduled_date"
					type="date"
					:label="__('Scheduled Date')"
					variant="outline"
				/>
				<FormControl
					v-model="quizDoc.scheduled_time"
					type="time"
					:label="__('Scheduled Time')"
					variant="outline"
					format="h:mm A"
				/>
			</div>
		</div>
	</div>

	<Question
		v-model="showQuestionModal"
		:questionDetail="currentQuestion"
		v-model:quiz="quizDetails"
		:title="currentQuestion.question ? __('Edit Question') : __('Add Question')"
	/>
	<QuestionImportModal
		v-if="quizDoc?.name && !isNewQuiz"
		v-model="showQuestionImportModal"
		:quiz-name="quizDoc.name"
		@imported="onQuestionsImported"
	/>
</template>
<script setup>
import {
	Breadcrumbs,
	createResource,
	FormControl,
	ListView,
	ListHeader,
	ListHeaderItem,
	ListRows,
	ListRow,
	ListRowItem,
	ListSelectBanner,
	ListFooter,
	Button,
	usePageMeta,
	toast,
	createDocumentResource,
	Badge,
	LoadingIndicator,
	Tooltip,
} from 'frappe-ui'
import BooleanSwitch from '@/components/Controls/BooleanSwitch.vue'
import {
	computed,
	reactive,
	ref,
	onMounted,
	inject,
	getCurrentInstance,
	watch,
} from 'vue'
import {
	useKeyboardShortcuts,
	saveShortcut,
} from '@/composables/useKeyboardShortcuts'
import ShortcutTooltip from '@/components/ShortcutTooltip.vue'
import { sessionStore } from '../stores/session'

import { useRouter } from 'vue-router'
import { sanitizeHTML } from '@/utils'
import { sanitizeRichHTML } from '@/utils/sanitizeRichHTML'
import Question from '@/components/Modals/Question.vue'
import QuestionImportModal from '@/components/Modals/QuestionImportModal.vue'
import EmptyStateLayout from '@/components/Layouts/EmptyStateLayout.vue'
import BackButton from '@/components/BackButton.vue'

const { brand } = sessionStore()
const pageLength = ref(20)
const showQuestionModal = ref(false)
const showQuestionImportModal = ref(false)
const currentQuestion = reactive({
	question: '',
	marks: 0,
	name: '',
})
const user = inject('$user')
const router = useRouter()
const readOnlyMode = window.read_only_mode
const { $dialog } = getCurrentInstance().appContext.config.globalProperties

const deleteQuiz = () => {
	$dialog({
		title: __('Delete this quiz?'),
		message: __(
			'Deleting this quiz permanently removes it and its submissions. This action cannot be undone. Are you sure you want to continue?'
		),
		actions: [
			{
				label: __('Delete'),
				theme: 'red',
				variant: 'solid',
				onClick({ close }) {
					quizDetails.value?.delete
						.submit()
						.then(() => {
							toast.success(__('Quiz deleted successfully'))
							router.push({ name: 'Quizzes' })
						})
						.catch((err) => {
							toast.error(err.messages?.[0] || __('Could not delete the quiz'))
						})
					close()
				},
			},
		],
	})
}

const props = defineProps({
	quizID: {
		type: String,
		required: true,
	},
})

const isNewQuiz = computed(() => props.quizID === 'new')

const draftQuiz = reactive({
	title: '',
	max_attempts: 1,
	duration: 0,
	total_marks: 0,
	passing_percentage: 0,
	show_answers: false,
	show_submission_history: false,
	shuffle_questions: false,
	limit_questions_to: null,
	enable_negative_marking: false,
	marks_to_cut: 0,
	scheduled_date: '',
	scheduled_time: '',
	questions: [],
})

// New quizzes have no doc yet — the form edits a local draft until Save
// inserts it. Existing quizzes load their doc through the resource.
const quizDoc = computed(() =>
	isNewQuiz.value ? draftQuiz : quizDetails.value?.doc
)

const formIsDirty = computed(() =>
	isNewQuiz.value ? true : Boolean(quizDetails.value?.isDirty)
)

const quizLoading = computed(() =>
	isNewQuiz.value ? false : Boolean(quizDetails.value?.loading)
)

const questions = computed(() => {
	return quizDoc.value?.questions || []
})

const quizDetails = ref(null)

// createDocumentResource requires a name, so new quizzes get one only after
// the first Save (insert) succeeds. The route stays on this component when
// that happens (same name, new param), so watch for the change instead of
// relying on a remount.
const ensureQuizDetails = () => {
	if (isNewQuiz.value || quizDetails.value) return
	quizDetails.value = createDocumentResource({
		doctype: 'LMS Quiz',
		name: props.quizID,
		auto: false,
	})
	quizDetails.value.reload()
}

onMounted(ensureQuizDetails)
watch(() => props.quizID, ensureQuizDetails)

// ignoreTyping: false so Cmd/Ctrl+S saves even while the cursor is in a field.
useKeyboardShortcuts({
	ignoreTyping: false,
	shortcuts: [saveShortcut(() => submitQuiz())],
})

const insertQuiz = createResource({
	url: 'frappe.client.insert',
	makeParams() {
		return {
			doc: {
				doctype: 'LMS Quiz',
				...draftQuiz,
				total_marks: calculateTotalMarks(),
			},
		}
	},
})

const validateTitle = () => {
	quizDoc.value.title = sanitizeHTML(quizDoc.value.title.trim())
}

const submitQuiz = () => {
	// Nothing to save once the quiz has been deleted (doc is null).
	if (!quizDoc.value) return
	validateTitle()
	if (isNewQuiz.value) {
		createQuiz()
		return
	}
	quizDetails.value?.setValue.submit(
		{
			...quizDoc.value,
			total_marks: calculateTotalMarks(),
		},
		{
			onSuccess(data) {
				quizDoc.value.total_marks = data.total_marks
				toast.success(__('Quiz updated successfully'))
			},
			onError(err) {
				toast.error(err.messages?.[0] || err)
			},
		}
	)
}

const createQuiz = () => {
	insertQuiz.submit(
		{},
		{
			onSuccess(data) {
				toast.success(__('Quiz created successfully'))
				router.replace({
					name: 'QuizForm',
					params: { quizID: data.name },
				})
			},
			onError(err) {
				toast.error(err.messages?.[0] || err)
			},
		}
	)
}

const calculateTotalMarks = () => {
	let totalMarks = 0
	if (
		quizDoc.value?.limit_questions_to &&
		quizDoc.value?.questions.length > 0
	)
		return (
			quizDoc.value.questions[0].marks * quizDoc.value.limit_questions_to
		)

	quizDoc.value?.questions.forEach((question) => {
		totalMarks += question.marks
	})
	return totalMarks
}

const questionColumns = computed(() => {
	return [
		{
			label: __('ID'),
			key: 'question',
			width: '10rem',
		},
		{
			label: __('Question'),
			key: __('question_detail'),
			width: '40rem',
		},
		{
			label: __('Marks'),
			key: 'marks',
			width: '5rem',
		},
	]
})

const openQuestionModal = (question = null) => {
	if (question) {
		currentQuestion.question = question.question
		currentQuestion.marks = question.marks
		currentQuestion.name = question.name
	} else {
		currentQuestion.question = ''
		currentQuestion.marks = 0
		currentQuestion.name = ''
	}
	showQuestionModal.value = true
}

const openQuestionImportModal = () => {
	showQuestionImportModal.value = true
}

const onQuestionsImported = () => {
	quizDetails.value?.reload()
}

const deleteQuestionResource = createResource({
	url: 'lms.lms.api.delete_documents',
	makeParams(values) {
		return {
			doctype: 'LMS Quiz Question',
			documents: values.questions,
		}
	},
})

const deleteQuestions = (selections, unselectAll) => {
	deleteQuestionResource.submit(
		{
			questions: Array.from(selections),
		},
		{
			onSuccess() {
				toast.success(__('Questions deleted successfully'))
				quizDetails.value?.reload()
				unselectAll()
			},
		}
	)
}

const breadcrumbs = computed(() => {
	const crumbs = [
		{
			label: __('Quizzes'),
			route: {
				name: 'Quizzes',
			},
		},
	]

	if (quizDoc.value?.title) {
		crumbs.push({
			label: quizDoc.value.title,
			route: { name: 'QuizForm', params: { quizID: props.quizID } },
		})
	}
	return crumbs
})

usePageMeta(() => {
	return {
		title: isNewQuiz.value
			? __('New Quiz')
			: quizDoc.value?.title,
		icon: brand.favicon,
	}
})
</script>
