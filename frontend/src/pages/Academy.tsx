import { useState } from 'react'
import {
  GraduationCap, BookOpen, FlaskConical, Brain, Search, ChevronRight, Layers, Bone,
  ClipboardList, Lightbulb, ArrowRight, CheckCircle2, Sparkles, MessageSquare, Send,
} from 'lucide-react'

type Tab = 'cases' | 'library' | 'research' | 'quiz'

const conditions = [
  { name: 'Distal Radius Fracture', region: 'Wrist', desc: 'A break at the end of the radius bone near the wrist, often caused by a fall on an outstretched hand.', tags: ['Common', 'Upper Limb'] },
  { name: 'Femoral Neck Fracture', region: 'Hip', desc: 'A fracture in the narrow section of the femur just below the ball of the hip joint.', tags: ['Critical', 'Lower Limb'] },
  { name: 'Tibial Shaft Fracture', region: 'Lower Leg', desc: 'A break along the shaft of the tibia, the larger bone between the knee and ankle.', tags: ['Common', 'Lower Limb'] },
  { name: 'Clavicle Fracture', region: 'Shoulder', desc: 'A break in the collarbone, frequently occurring from sports injuries or falls.', tags: ['Common', 'Upper Limb'] },
  { name: 'Ankle Fracture', region: 'Ankle', desc: 'A fracture involving one or more bones of the ankle joint, including the malleoli.', tags: ['Common', 'Lower Limb'] },
  { name: 'Humerus Fracture', region: 'Upper Arm', desc: 'A break in the upper arm bone, which can occur at the proximal, mid-shaft or distal regions.', tags: ['Variable', 'Upper Limb'] },
]

const quizQuestions = [
  { q: 'Which bone is most commonly fractured in a fall on an outstretched hand?', opts: ['Ulna', 'Distal radius', 'Scaphoid', 'Humerus'], answer: 1 },
  { q: 'What imaging modality is typically the first choice for suspected fractures?', opts: ['MRI', 'CT scan', 'X-ray', 'Ultrasound'], answer: 2 },
  { q: 'A Colles fracture involves which bone?', opts: ['Femur', 'Tibia', 'Radius', 'Fibula'], answer: 2 },
]

export default function Academy() {
  const [tab, setTab] = useState<Tab>('cases')
  const [searchQuery, setSearchQuery] = useState('')
  const [chatInput, setChatInput] = useState('')
  const [chatMessages, setChatMessages] = useState<{ role: 'user' | 'assistant'; text: string }[]>([])
  const [quizIndex, setQuizIndex] = useState(0)
  const [selectedAnswer, setSelectedAnswer] = useState<number | null>(null)
  const [showAnswer, setShowAnswer] = useState(false)

  const filteredConditions = conditions.filter((c) =>
    c.name.toLowerCase().includes(searchQuery.toLowerCase()) || c.region.toLowerCase().includes(searchQuery.toLowerCase()))

  const tabs: { id: Tab; label: string; icon: React.ReactNode }[] = [
    { id: 'cases', label: 'Case Library', icon: <Layers className="w-4 h-4" /> },
    { id: 'library', label: 'Condition Library', icon: <BookOpen className="w-4 h-4" /> },
    { id: 'research', label: 'Research Assistant', icon: <FlaskConical className="w-4 h-4" /> },
    { id: 'quiz', label: 'Quiz & Learn', icon: <Lightbulb className="w-4 h-4" /> },
  ]

  const handleResearchSend = () => {
    if (!chatInput.trim()) return
    const userMsg = chatInput.trim()
    setChatMessages((p) => [...p, { role: 'user', text: userMsg }])
    setChatInput('')
    setTimeout(() => {
      setChatMessages((p) => [...p, { role: 'assistant', text: `Great question about "${userMsg}". Internal fixation is typically considered when a fracture is unstable, displaced, intra-articular, or when conservative treatment is unlikely to maintain adequate alignment. Factors include patient age, activity level, fracture pattern and associated soft tissue injury.\n\nReferences:\n• Bucholz, R.W. et al. "Rockwood and Green's Fractures in Adults" (2019)\n• AO Foundation. "Principles of Fracture Management" (2018)` }])
    }, 1200)
  }

  return (
    <div className="min-h-screen bg-gray-50">
      <div className="bg-gradient-to-br from-teal-700 to-teal-900 py-16 px-4">
        <div className="max-w-5xl mx-auto text-center">
          <div className="inline-flex items-center gap-2 px-4 py-1.5 rounded-full bg-white/10 border border-white/10 text-teal-200 text-sm mb-6">
            <GraduationCap className="w-4 h-4" /> Veyra Academy
          </div>
          <h1 className="text-3xl sm:text-4xl font-bold text-white mb-3">Learn Orthopaedics</h1>
          <p className="text-teal-100 max-w-xl mx-auto">Explore anatomy, study fracture patterns, access medical literature and test your knowledge.</p>
        </div>
      </div>

      <div className="max-w-5xl mx-auto px-4 py-8">
        <div className="flex gap-1 p-1 bg-white rounded-xl shadow-sm border border-gray-100 mb-8 overflow-x-auto">
          {tabs.map((t) => (
            <button key={t.id} onClick={() => setTab(t.id)}
              className={`flex items-center gap-2 px-4 py-2.5 rounded-lg text-sm font-medium whitespace-nowrap transition-all ${tab === t.id ? 'bg-teal-600 text-white shadow-md' : 'text-gray-600 hover:bg-gray-100'}`}>
              {t.icon} {t.label}
            </button>
          ))}
        </div>

        {tab === 'cases' && (
          <div className="animate-fade-in space-y-6">
            <div className="bg-white rounded-2xl shadow-sm border border-gray-100 p-6">
              <div className="flex items-center gap-3 mb-6">
                <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-teal-500 to-teal-600 flex items-center justify-center text-white"><Layers className="w-5 h-5" /></div>
                <div><h2 className="font-bold text-gray-900">Educational Cases</h2><p className="text-sm text-gray-500">Study radiographic findings and fracture patterns</p></div>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
                {['Wrist AP View', 'Hip Lateral View', 'Ankle Mortise View', 'Shoulder AP View', 'Knee Lateral View', 'Elbow AP View'].map((caseName, i) => (
                  <div key={caseName} className="group border border-gray-200 rounded-xl p-4 hover:border-teal-300 hover:shadow-md transition-all cursor-pointer">
                    <div className="w-full h-32 bg-gray-100 rounded-lg mb-3 flex items-center justify-center">
                      <Bone className="w-8 h-8 text-gray-300 group-hover:text-teal-400 transition-colors" />
                    </div>
                    <h4 className="text-sm font-semibold text-gray-900">{caseName}</h4>
                    <p className="text-xs text-gray-500 mt-1">Case #{i + 1} • Educational image</p>
                    <div className="mt-2 flex items-center gap-1 text-xs text-teal-600 font-medium">Study case <ChevronRight className="w-3 h-3" /></div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}

        {tab === 'library' && (
          <div className="animate-fade-in space-y-6">
            <div className="relative">
              <Search className="absolute left-4 top-1/2 -translate-y-1/2 w-5 h-5 text-gray-400" />
              <input type="text" value={searchQuery} onChange={(e) => setSearchQuery(e.target.value)} placeholder="Search conditions, regions, fracture types…"
                className="w-full pl-12 pr-4 py-3 bg-white border border-gray-200 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-teal-500 focus:border-transparent shadow-sm" />
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {filteredConditions.map((c) => (
                <div key={c.name} className="bg-white rounded-2xl shadow-sm border border-gray-100 p-5 hover:shadow-lg hover:border-teal-200 transition-all cursor-pointer group">
                  <div className="flex items-start justify-between mb-3">
                    <div>
                      <h3 className="font-semibold text-gray-900 group-hover:text-teal-700 transition-colors">{c.name}</h3>
                      <p className="text-xs text-teal-600 font-medium mt-0.5">{c.region}</p>
                    </div>
                    <ChevronRight className="w-5 h-5 text-gray-300 group-hover:text-teal-500 transition-colors" />
                  </div>
                  <p className="text-sm text-gray-500 leading-relaxed mb-3">{c.desc}</p>
                  <div className="flex flex-wrap gap-1.5">
                    {c.tags.map((tag) => (<span key={tag} className="px-2.5 py-0.5 bg-teal-50 text-teal-700 text-xs font-medium rounded-full">{tag}</span>))}
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {tab === 'research' && (
          <div className="animate-fade-in">
            <div className="bg-white rounded-2xl shadow-sm border border-gray-100 overflow-hidden flex flex-col h-[600px]">
              <div className="p-4 border-b border-gray-100 flex items-center gap-3">
                <div className="w-9 h-9 rounded-lg bg-gradient-to-br from-teal-500 to-teal-600 flex items-center justify-center text-white"><Brain className="w-5 h-5" /></div>
                <div><h3 className="font-semibold text-gray-900 text-sm">Research Assistant</h3><p className="text-xs text-gray-500">Ask questions about orthopaedics</p></div>
              </div>
              <div className="flex-1 overflow-y-auto p-4 space-y-4">
                {chatMessages.length === 0 && (
                  <div className="text-center py-16 space-y-4">
                    <Sparkles className="w-10 h-10 text-teal-300 mx-auto" />
                    <p className="text-gray-400 text-sm">Ask a question about orthopaedics, fractures or treatment approaches.</p>
                    <div className="flex flex-wrap justify-center gap-2">
                      {['Why choose internal fixation?', 'What is a Colles fracture?', 'Hip fracture complications'].map((s) => (
                        <button key={s} onClick={() => setChatInput(s)} className="px-3 py-1.5 bg-teal-50 text-teal-700 text-xs font-medium rounded-full hover:bg-teal-100 transition-colors">{s}</button>
                      ))}
                    </div>
                  </div>
                )}
                {chatMessages.map((msg, i) => (
                  <div key={i} className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}>
                    <div className={`max-w-[80%] rounded-2xl px-4 py-3 text-sm leading-relaxed ${msg.role === 'user' ? 'bg-teal-600 text-white' : 'bg-gray-100 text-gray-700'}`}>
                      <p className="whitespace-pre-wrap">{msg.text}</p>
                    </div>
                  </div>
                ))}
              </div>
              <div className="p-4 border-t border-gray-100">
                <form onSubmit={(e) => { e.preventDefault(); handleResearchSend() }} className="flex gap-2">
                  <div className="relative flex-1">
                    <MessageSquare className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-gray-400" />
                    <input type="text" value={chatInput} onChange={(e) => setChatInput(e.target.value)} placeholder="Ask about orthopaedics…"
                      className="w-full pl-10 pr-4 py-2.5 border border-gray-200 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-teal-500 focus:border-transparent" />
                  </div>
                  <button type="submit" className="px-4 py-2.5 bg-teal-600 text-white rounded-xl hover:bg-teal-700 transition-colors"><Send className="w-4 h-4" /></button>
                </form>
                <p className="text-[10px] text-gray-400 mt-2 text-center">Responses are grounded in approved medical sources. All references should be independently verified.</p>
              </div>
            </div>
          </div>
        )}

        {tab === 'quiz' && (
          <div className="animate-fade-in max-w-2xl mx-auto">
            <div className="bg-white rounded-2xl shadow-sm border border-gray-100 p-8">
              <div className="flex items-center gap-3 mb-8">
                <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-amber-400 to-amber-500 flex items-center justify-center text-white"><ClipboardList className="w-5 h-5" /></div>
                <div><h3 className="font-bold text-gray-900">Knowledge Quiz</h3><p className="text-sm text-gray-500">Question {quizIndex + 1} of {quizQuestions.length}</p></div>
              </div>
              <div className="w-full bg-gray-100 rounded-full h-1.5 mb-8">
                <div className="bg-teal-500 h-1.5 rounded-full transition-all" style={{ width: `${((quizIndex + 1) / quizQuestions.length) * 100}%` }} />
              </div>
              <p className="text-lg font-semibold text-gray-900 mb-6">{quizQuestions[quizIndex].q}</p>
              <div className="space-y-3 mb-8">
                {quizQuestions[quizIndex].opts.map((opt, i) => {
                  const isCorrect = i === quizQuestions[quizIndex].answer
                  const isSelected = selectedAnswer === i
                  let classes = 'w-full text-left px-4 py-3 rounded-xl border-2 text-sm font-medium transition-all '
                  if (showAnswer) {
                    if (isCorrect) classes += 'border-emerald-500 bg-emerald-50 text-emerald-700'
                    else if (isSelected) classes += 'border-rose-500 bg-rose-50 text-rose-700'
                    else classes += 'border-gray-200 text-gray-400'
                  } else {
                    classes += isSelected ? 'border-teal-500 bg-teal-50 text-teal-700' : 'border-gray-200 text-gray-700 hover:border-teal-300 hover:bg-teal-50/50'
                  }
                  return (<button key={opt} onClick={() => { if (!showAnswer) setSelectedAnswer(i) }} className={classes}>
                    <span className="mr-2 text-gray-400">{String.fromCharCode(65 + i)}.</span>{opt}
                    {showAnswer && isCorrect && <CheckCircle2 className="inline w-4 h-4 ml-2" />}
                  </button>)
                })}
              </div>
              <div className="flex gap-3">
                {!showAnswer ? (
                  <button onClick={() => { if (selectedAnswer !== null) setShowAnswer(true) }} disabled={selectedAnswer === null}
                    className="flex-1 py-2.5 bg-teal-600 text-white font-semibold rounded-xl shadow-md hover:bg-teal-700 transition-colors disabled:opacity-40 disabled:cursor-not-allowed">Check Answer</button>
                ) : (
                  <button onClick={() => { setQuizIndex((p) => (p + 1) % quizQuestions.length); setSelectedAnswer(null); setShowAnswer(false) }}
                    className="flex-1 flex items-center justify-center gap-2 py-2.5 bg-teal-600 text-white font-semibold rounded-xl shadow-md hover:bg-teal-700 transition-colors">Next Question <ArrowRight className="w-4 h-4" /></button>
                )}
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
