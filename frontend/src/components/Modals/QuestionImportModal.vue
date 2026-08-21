<template>
	<Dialog v-model:open="show" size="4xl" bare>
		<template #default>
			<div class="p-5">
				<div class="flex items-start justify-between">
					<div>
						<div class="text-lg-semibold text-ink-gray-9">
							{{ __('Import Questions from .txt') }}
						</div>
						<p class="mt-1 text-sm text-ink-gray-5">
							{{
								__(
									'Upload a text file with questions and lettered options, or paste the content below.'
								)
							}}
						</p>
					</div>
					<button
						class="text-ink-gray-4 hover:text-ink-gray-7"
						aria-label="Close"
						@click="show = false"
					>
						<span class="lucide-x size-5" />
					</button>
				</div>

				<div class="mt-5 space-y-5">
					<div class="flex flex-wrap items-center gap-2">
						<input
							ref="fileInput"
							type="file"
							accept=".txt,text/plain"
							class="hidden"
							@change="onFileSelected"
						/>
						<Button variant="outline" @click="fileInput?.click()">
							<template #prefix>
								<span class="lucide-upload size-4" />
							</template>
							{{ __('Choose .txt file') }}
						</Button>
						<Button variant="ghost" @click="downloadSample()">
							<template #prefix>
								<span class="lucide-file-down size-4" />
							</template>
							{{ __('Download sample') }}
						</Button>
						<span v-if="fileName" class="text-sm text-ink-gray-5">
							{{ fileName }}
						</span>
					</div>

					<FormControl
						v-model="fileText"
						:label="__('Questions')"
						type="textarea"
						class="w-full"
						placeholder="What is the capital of France?&#10;a) Paris*&#10;b) London&#10;c) Berlin&#10;d) Madrid"
					/>

					<div class="rounded border border-outline-elevation-2 bg-surface-gray-2 p-3 text-sm text-ink-gray-6">
						<div class="mb-1">Format</div>
						<pre class="whitespace-pre-wrap font-mono text-xs leading-relaxed text-ink-gray-6">{{ formatHint }}</pre>
					</div>

					<div class="flex items-center justify-end gap-2">
						<Button variant="ghost" @click="show = false">
							{{ __('Cancel') }}
						</Button>
						<Button variant="outline" :disabled="!fileText.trim()" @click="parse">
							{{ __('Preview Questions') }}
						</Button>
						<Button
							variant="solid"
							:disabled="!parsedQuestions.length || importing"
							:loading="importing"
							@click="importQuestions"
						>
							{{
								parsedQuestions.length
									? __('Import {0} question(s)', [parsedQuestions.length])
									: __('Import')
							}}
						</Button>
					</div>

					<div v-if="parseErrors.length" class="rounded border border-red-300 bg-red-50 p-3">
						<div class="mb-1 text-sm font-medium text-red-700">
							{{ __('Some questions could not be read') }}
						</div>
						<ul class="list-disc space-y-1 pl-5 text-xs text-red-600">
							<li v-for="err in parseErrors" :key="err.index">
								{{ __('Block {0}: {1}', [err.index, err.message]) }}
							</li>
						</ul>
					</div>

					<div v-if="parsedQuestions.length" class="overflow-hidden rounded border border-outline-elevation-2">
						<div class="border-b border-outline-elevation-2 bg-surface-gray-2 px-3 py-2 text-sm font-medium text-ink-gray-7">
							{{ __(`Preview ({0} questions)`, [parsedQuestions.length]) }}
						</div>
						<div class="max-h-80 divide-y divide-outline-elevation-2 overflow-y-auto">
							<div
								v-for="(question, qIndex) in parsedQuestions"
								:key="qIndex"
								class="px-3 py-2"
							>
								<div class="text-sm font-medium text-ink-gray-9">
									{{ qIndex + 1 }}. {{ question.question }}
								</div>
								<ul class="mt-1 space-y-0.5 pl-5 text-sm text-ink-gray-6">
									<li
										v-for="option in question.options"
										:key="option.label"
									>
										<span
											class="font-medium"
											:class="option.correct ? 'text-green-700' : ''"
										>
											{{ option.label }}. {{ option.text }}
										</span>
										<span v-if="option.correct" class="ml-1 text-xs text-green-600">
											{{ __('(correct)') }}
										</span>
									</li>
								</ul>
							</div>
						</div>
					</div>
				</div>
			</div>
		</template>
	</Dialog>
</template>
<script setup>
import { ref, computed } from 'vue'
import { Dialog, FormControl, Button, createResource, toast } from 'frappe-ui'
import {
	parseQuestionsTxt,
	SAMPLE_QUESTIONS_TXT,
} from '@/utils/parseQuestionsTxt'

const show = defineModel()
const props = defineProps({
	quizName: {
		type: String,
		required: true,
	},
})

const emit = defineEmits(['imported'])

const fileInput = ref(null)
const fileName = ref('')
const fileText = ref('')
const parsedQuestions = ref([])
const parseErrors = ref([])
const importing = ref(false)

const formatHint = `What is the capital of France?
a) Paris*
b) London
c) Berlin
d) Madrid

Which planet is called the Red Planet?
a) Venus
b) Mars*
c) Jupiter
d) Saturn`

const onFileSelected = (event) => {
	const file = event.target.files?.[0]
	if (!file) return
	fileName.value = file.name
	const reader = new FileReader()
	reader.onload = () => {
		fileText.value = String(reader.result || '')
	}
	reader.readAsText(file)
}

const downloadSample = () => {
	const blob = new Blob([SAMPLE_QUESTIONS_TXT], { type: 'text/plain' })
	const url = URL.createObjectURL(blob)
	const link = document.createElement('a')
	link.href = url
	link.download = 'questions-sample.txt'
	document.body.appendChild(link)
	link.click()
	link.remove()
	URL.revokeObjectURL(url)
}

const parse = () => {
	const result = parseQuestionsTxt(fileText.value)
	parsedQuestions.value = result.questions.map((question) => {
		const options = []
		for (let counter = 1; counter <= 10; counter++) {
			const text = question[`option_${counter}`]
			if (!text) continue
			options.push({
				label: String.fromCharCode(96 + counter),
				text,
				correct: Boolean(question[`is_correct_${counter}`]),
			})
		}
		return { ...question, options }
	})
	parseErrors.value = result.errors

	if (!result.questions.length) {
		toast.error(
			result.errors[0]?.message || __('No questions could be parsed.')
		)
	}
}

const importResource = createResource({
	url: 'lms.lms.api.import_quiz_questions',
	makeParams(values) {
		return {
			quiz: props.quizName,
			questions: values.questions,
		}
	},
})

const importQuestions = () => {
	if (!parsedQuestions.value.length) return
	importing.value = true
	const questions = parsedQuestions.value.map((question) => {
		const doc = { question: question.question, type: 'Choices', marks: 1 }
		for (let counter = 1; counter <= 10; counter++) {
			doc[`option_${counter}`] = question[`option_${counter}`]
			doc[`is_correct_${counter}`] = question[`is_correct_${counter}`]
		}
		return doc
	})

	importResource.submit(
		{ questions },
		{
			onSuccess(data) {
				importing.value = false
				const errorCount = data.errors?.length || 0
				if (data.created) {
					toast.success(
						__('Imported {0} question(s) into the quiz', [data.created])
					)
				} else {
					toast.warning(__('No questions were imported'))
				}
				if (errorCount) {
					toast.warning(
						__('{0} question(s) were skipped', [errorCount])
					)
					parseErrors.value = [
						...parseErrors.value,
						...data.errors.map((err) => ({
							index: err.index,
							message: err.message,
						})),
					]
				}
				if (data.message) {
					toast.warning(data.message)
				}
				emit('imported')
				show.value = false
				reset()
			},
			onError(err) {
				importing.value = false
				toast.error(err.messages?.[0] || err)
			},
		}
	)
}

const reset = () => {
	fileName.value = ''
	fileText.value = ''
	parsedQuestions.value = []
	parseErrors.value = []
	if (fileInput.value) {
		fileInput.value.value = ''
	}
}
</script>