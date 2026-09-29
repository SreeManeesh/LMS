<template>
	<Dialog v-model:open="show" size="3xl" bare>
		<template #default>
			<div class="p-5 space-y-5">
				<div class="text-lg-semibold text-ink-gray-9 mb-5">
					{{ __(props.title) }}
				</div>
				<BooleanSwitch
					v-if="!editMode"
					size="sm"
					:label="__('Choose an existing question')"
					:description="__('Select from questions you have already created')"
					v-model="chooseFromExisting"
					class="!p-0"
				/>
				<div v-if="!chooseFromExisting || editMode">
					<div>
						<label class="block text-p-sm-medium text-ink-gray-7 mb-1.5">
							{{ __('Question') }}
						</label>
						<RichTextEditor
							:content="question.question"
							@change="(val) => (question.question = val)"
							:editable="true"
							:fixedMenu="true"
							editorClass="prose-sm max-w-none border-b border-x border-outline-elevation-2 bg-surface-gray-2 rounded-b-md py-1 px-2 min-h-[7rem]"
						/>
					</div>
					<div class="grid grid-cols-2 gap-8 mt-4">
						<FormControl
							v-model="question.marks"
							:label="__('Marks')"
							type="number"
						/>
						<FormControl
							:label="__('Type')"
							v-model="question.type"
							type="select"
							:options="[
							'Choices',
							'Dropdown',
							'Multiple Select',
							'User Input',
							'Text Input',
							'Numeric Input',
							'Open Ended',
							'Drag and Drop',
							'Image Mapped Input',
							'Math Expression Input',
							'Staff Graded Points',
							'Custom JavaScript',
							'Custom Python',
							'Circuit Schematic Builder',
						]"
							class="pb-2"
							:required="true"
						/>
					</div>
					<div
						v-if="['Choices', 'Dropdown', 'Multiple Select'].includes(question.type)"
						class="text-base-semibold text-ink-gray-9 mb-5 mt-10"
					>
						{{ __('Options') }}
					</div>
					<div
						v-else-if="question.type == 'User Input'"
						class="text-base-semibold text-ink-gray-9 mb-5 mt-5"
					>
						{{ __('Possibilities') }}
					</div>
					<div
						v-if="['Choices', 'Dropdown', 'Multiple Select'].includes(question.type)"
						class="grid grid-cols-2 gap-x-8 gap-y-4"
					>
						<div
							v-for="n in visibleOptionCount"
							:key="n"
							class="space-y-4 py-2"
						>
							<div class="flex items-center justify-between">
								<label class="block text-p-sm-medium text-ink-gray-7">
									{{ __('Option') + ' ' + n }}
								</label>
								<Button
									v-if="visibleOptionCount > 2"
									variant="ghost"
									size="sm"
									:label="__('Remove option')"
									@click="removeOption(n)"
								>
									<span class="lucide-trash-2 size-4" />
								</Button>
							</div>
							<FormControl
								v-model="question[`option_${n}`]"
								:required="n <= 2 ? true : false"
							/>
							<FormControl
								:label="__('Explanation')"
								v-model="question[`explanation_${n}`]"
							/>
							<BooleanSwitch
								size="sm"
								:label="__('Correct Answer')"
								:description="__('Mark this option as a correct answer.')"
								v-model="question[`is_correct_${n}`]"
							/>
						</div>
					</div>
					<div v-if="['Choices', 'Dropdown', 'Multiple Select'].includes(question.type)" class="mt-4">
						<Button
							v-if="visibleOptionCount < MAX_OPTIONS"
							@click="addOption()"
						>
							<template #prefix>
								<span class="lucide-plus size-4" />
							</template>
							{{ __('Add Option') }}
						</Button>
					</div>
					<div v-else-if="question.type == 'User Input'">
						<div class="grid grid-cols-2 gap-x-8 gap-y-4 py-2">
							<div
								v-for="n in visiblePossibilityCount"
								:key="n"
								class="flex items-end gap-2"
							>
								<FormControl
									class="flex-1"
									:label="__('Possibility') + ' ' + n"
									v-model="question[`possibility_${n}`]"
									:required="n == 1 ? true : false"
								/>
								<Button
									v-if="visiblePossibilityCount > 1"
									variant="ghost"
									:label="__('Remove possibility')"
									@click="removePossibility(n)"
								>
									<span class="lucide-trash-2 size-4" />
								</Button>
							</div>
						</div>
						<div class="mt-4">
							<Button
								v-if="visiblePossibilityCount < MAX_OPTIONS"
								@click="addPossibility()"
							>
								<template #prefix>
									<span class="lucide-plus size-4" />
								</template>
								{{ __('Add Possibility') }}
							</Button>
						</div>
					</div>
					<div v-else-if="question.type == 'Numeric Input'">
						<div class="text-base-semibold text-ink-gray-9 mb-5 mt-5">
							{{ __('Numeric Answer') }}
						</div>
						<div class="grid grid-cols-2 gap-x-8 gap-y-4 py-2">
							<FormControl
								v-model="question.answer"
								:label="__('Answer')"
								type="number"
								:required="true"
							/>
							<FormControl
								v-model="question.tolerance"
								:label="__('Tolerance')"
								type="number"
								:description="__('Accepted deviation from the answer. 0 means an exact match.')"
							/>
						</div>
					</div>

					<!-- Problem settings: attempts, adaptive hints and per-type
					     configuration. Shown for every freshly authored question. -->
					<div class="space-y-4 border-t border-outline-gray-2 pt-4 mt-4">
						<div class="text-base-semibold text-ink-gray-9">
						{{ __('Problem settings') }}
					</div>
					<div class="grid grid-cols-2 gap-x-8 gap-y-4">
						<FormControl
							v-model="question.max_attempts"
							:label="__('Max attempts')"
							type="number"
							:description="__('0 = unlimited attempts. After a wrong attempt, a hint is revealed for each missed chance.')"
						/>
					</div>
					<div v-if="question.type == 'Image Mapped Input'">
						<div class="text-p-sm-medium text-ink-gray-7 mb-1.5">
							{{ __('Image') }}
						</div>
						<FileUploader
							:fileTypes="['image/*']"
							@success="(data) => (question.image = data.file_url)"
						/>
						<p v-if="question.image" class="mt-1.5 text-p-sm text-ink-gray-7">
							{{ question.image }}
						</p>
					</div>
					<div v-if="configTypes.includes(question.type)" class="space-y-1.5">
						<label class="block text-p-sm-medium text-ink-gray-7">
							{{ __('Config (JSON)') }}
						</label>
						<textarea
							v-model="question.config"
							rows="5"
							class="block w-full resize-y rounded-md border border-outline-gray-2 bg-surface-base px-3 py-2 font-mono text-p-sm text-ink-gray-8 focus:border-outline-gray-3 focus:outline-none"
							:placeholder="configPlaceholder"
						></textarea>
						<p class="text-p-sm text-ink-gray-5">{{ configHelp }}</p>
					</div>
					<FormControl
						v-model="question.hints"
						type="textarea"
						:label="__('Hints (one per line)')"
						:description="__('Shown one at a time after wrong attempts.')"
					/>
					<FormControl
						v-model="question.final_feedback"
						type="textarea"
						:label="__('Final feedback')"
						:description="__('Shown to the student after the last hint is used.')"
					/>
					<p v-if="manualTypes.includes(question.type)" class="text-p-sm text-ink-gray-5">
						{{ __('This type is graded manually by an instructor — answers are never auto-scored and code is never executed.') }}
					</p>
				</div>
				</div>
				<div v-else-if="chooseFromExisting" class="space-y-2">
					<Link
						v-model="existingQuestion.question"
						:label="__('Select a question')"
						doctype="LMS Question"
					/>
					<FormControl
						v-model="existingQuestion.marks"
						:label="__('Marks')"
						type="number"
					/>
				</div>
				<div class="flex items-center justify-end gap-x-2 mt-5">
					<Button variant="solid" @click="submitQuestion()">
						{{ __('Save') }}
					</Button>
				</div>
			</div>
		</template>
	</Dialog>
</template>
<script setup>
import { Dialog, FormControl, createResource, Button, toast, FileUploader } from 'frappe-ui'
import BooleanSwitch from '@/components/Controls/BooleanSwitch.vue'
import { watch, reactive, ref, inject, computed } from 'vue'
import Link from '@/components/Controls/Link.vue'
import { useOnboarding } from 'frappe-ui/frappe'
import RichTextEditor from '@/components/RichTextEditor.vue'

const show = defineModel()
const quiz = defineModel('quiz')
const chooseFromExisting = ref(false)
const editMode = ref(false)
const user = inject('$user')
const { updateOnboardingStep } = useOnboarding('learning')

const existingQuestion = reactive({
	question: '',
	marks: 1,
})

const question = reactive({
	question: '',
	type: 'Choices',
	marks: 1,
	answer: null,
	tolerance: 0,
	max_attempts: 0,
	hints: '',
	final_feedback: '',
	config: '',
	image: '',
})

const MAX_OPTIONS = 10
const visibleOptionCount = ref(2)
const visiblePossibilityCount = ref(1)

// Question type groups for the advanced "Problem settings" section.
const configTypes = [
	'Drag and Drop',
	'Image Mapped Input',
	'Math Expression Input',
]
const manualTypes = [
	'Open Ended',
	'Staff Graded Points',
	'Custom JavaScript',
	'Custom Python',
	'Circuit Schematic Builder',
]

const configPlaceholder = computed(() => {
	switch (question.type) {
		case 'Drag and Drop':
			return '{ "groups": [{"id":"lang","title":"Programming languages"}], "items": [{"id":"python","label":"Python"}], "mapping": {"python":"lang"} }'
		case 'Image Mapped Input':
			return '{ "regions": [{"id":"region-a","x":10,"y":10,"w":25,"h":25}], "correct_region": "region-a" }'
		case 'Math Expression Input':
			return '{ "answers": ["50*2"], "tolerance": 0.001 }'
		default:
			return ''
	}
})

const configHelp = computed(() => {
	switch (question.type) {
		case 'Drag and Drop':
			return __(
				'groups and items are shown to students; mapping (item id → group id) is the answer key.'
			)
		case 'Image Mapped Input':
			return __(
				'regions use % coordinates (x, y, w, h) on the uploaded image; correct_region is the answer key.'
			)
		case 'Math Expression Input':
			return __(
				'answers: accepted expressions using + - * / ^ ( ) and sqrt/abs/floor/ceil/sin/cos/tan/log/ln/exp, plus pi and e.'
			)
		default:
			return ''
	}
})

const populateFields = () => {
	let fields = ['option', 'is_correct', 'explanation', 'possibility']
	fields.forEach((field) => {
		for (let counter = 1; counter <= MAX_OPTIONS; counter++) {
			question[`${field}_${counter}`] = field === 'is_correct' ? false : null
		}
	})
}

populateFields()

const props = defineProps({
	title: {
		type: String,
		// Plain string: with defineModel() the compiler hoists the merged
		// props options to module scope, where `__` (a browser global) is not
		// guaranteed to exist yet — translate at render time instead (the
		// template already runs the title through `__`).
		default: 'Add new question',
	},
	questionDetail: {
		type: [Object, null],
		required: true,
	},
})

const questionData = createResource({
	url: 'frappe.client.get',
	makeParams() {
		return {
			doctype: 'LMS Question',
			name: props.questionDetail.question,
		}
	},
	auto: false,
	onSuccess(data) {
		editMode.value = true
		Object.keys(data).forEach((key) => {
			if (Object.hasOwn(question, key)) question[key] = data[key]
		})
		for (let counter = 1; counter <= MAX_OPTIONS; counter++) {
			question[`is_correct_${counter}`] = data[`is_correct_${counter}`]
				? true
				: false
		}
		visibleOptionCount.value = Math.max(
			2,
			...Array.from({ length: MAX_OPTIONS }, (_, i) =>
				data[`option_${i + 1}`] ? i + 1 : 0
			)
		)
		visiblePossibilityCount.value = Math.max(
			1,
			...Array.from({ length: MAX_OPTIONS }, (_, i) =>
				data[`possibility_${i + 1}`] ? i + 1 : 0
			)
		)
		question.marks = props.questionDetail.marks
	},
})

watch(show, () => {
	if (show.value) {
		editMode.value = false
		if (props.questionDetail.question) questionData.fetch()
		else {
			question.question = ''
			question.marks = 1
			question.type = 'Choices'
			question.answer = null
			question.tolerance = 0
			question.max_attempts = 0
			question.hints = ''
			question.final_feedback = ''
			question.config = ''
			question.image = ''
			existingQuestion.question = ''
			existingQuestion.marks = 1
			chooseFromExisting.value = false
			visibleOptionCount.value = 2
			visiblePossibilityCount.value = 1
			populateFields()
		}

		if (props.questionDetail.marks) question.marks = props.questionDetail.marks
	}
})

const questionRow = createResource({
	url: 'frappe.client.insert',
	makeParams(values) {
		return {
			doc: {
				doctype: 'LMS Quiz Question',
				parent: quiz.value.doc.name,
				parentfield: 'questions',
				parenttype: 'LMS Quiz',
				...values,
			},
		}
	},
})

const questionCreation = createResource({
	url: 'frappe.client.insert',
	makeParams(values) {
		return {
			doc: {
				doctype: 'LMS Question',
				...question,
			},
		}
	},
})

const addPossibility = () => {
	if (visiblePossibilityCount.value < MAX_OPTIONS)
		visiblePossibilityCount.value++
}

const removePossibility = (pos) => {
	if (visiblePossibilityCount.value <= 1) return
	for (let n = pos; n < visiblePossibilityCount.value; n++) {
		question[`possibility_${n}`] = question[`possibility_${n + 1}`]
	}
	question[`possibility_${visiblePossibilityCount.value}`] = null
	visiblePossibilityCount.value--
}

const addOption = () => {
	if (visibleOptionCount.value < MAX_OPTIONS) visibleOptionCount.value++
}

const removeOption = (pos) => {
	if (visibleOptionCount.value <= 2) return
	for (let n = pos; n < visibleOptionCount.value; n++) {
		question[`option_${n}`] = question[`option_${n + 1}`]
		question[`is_correct_${n}`] = question[`is_correct_${n + 1}`]
		question[`explanation_${n}`] = question[`explanation_${n + 1}`]
	}
	const last = visibleOptionCount.value
	question[`option_${last}`] = null
	question[`is_correct_${last}`] = false
	question[`explanation_${last}`] = null
	visibleOptionCount.value--
}

const submitQuestion = () => {
	if (props.questionDetail?.question) updateQuestion()
	else addQuestion()
}

const addQuestion = () => {
	if (chooseFromExisting.value) {
		addQuestionRow({
			question: existingQuestion.question,
			marks: existingQuestion.marks,
		})
	} else {
		questionCreation.submit(
			{},
			{
				onSuccess(data) {
					addQuestionRow({
						question: data.name,
						marks: question.marks,
					})
				},
				onError(err) {
					toast.error(err.messages?.[0] || err)
				},
			}
		)
	}
}

const addQuestionRow = (question) => {
	questionRow.submit(
		{
			...question,
		},
		{
			onSuccess() {
				if (user.data?.is_system_manager)
					updateOnboardingStep('create_first_quiz')

				show.value = false
				toast.success(__('Question added successfully'))
				quiz.value.reload()
				show.value = false
			},
			onError(err) {
				toast.error(err.messages?.[0] || err)
				show.value = false
			},
		}
	)
}

const questionUpdate = createResource({
	url: 'frappe.client.set_value',
	auto: false,
	makeParams(values) {
		return {
			doctype: 'LMS Question',
			name: questionData.data?.name,
			fieldname: {
				...question,
			},
		}
	},
})

const marksUpdate = createResource({
	url: 'frappe.client.set_value',
	auto: false,
	makeParams(values) {
		return {
			doctype: 'LMS Quiz Question',
			name: props.questionDetail.name,
			fieldname: {
				marks: question.marks,
			},
		}
	},
})

const updateQuestion = () => {
	questionUpdate.submit(
		{},
		{
			onSuccess() {
				marksUpdate.submit(
					{},
					{
						onSuccess() {
							show.value = false
							toast.success(__('Question updated successfully'))
							quiz.value.reload()
						},
					}
				)
			},
			onError(err) {
				toast.error(err.messages?.[0] || err)
			},
		}
	)
}
</script>
<style>
input[type='radio']:checked {
	background-color: theme('colors.gray.900') !important;
	border-color: theme('colors.gray.900') !important;
	--tw-ring-color: theme('colors.gray.900') !important;
}
</style>
