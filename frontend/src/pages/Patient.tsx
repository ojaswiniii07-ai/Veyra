import { useState, useRef, useCallback } from 'react'
import {
  Upload, Image as ImageIcon, X, Loader2, AlertTriangle, CheckCircle2, HelpCircle,
  FileText, ArrowRight, Info, Stethoscope, Activity, Download, RotateCcw, Bone, Heart,
} from 'lucide-react'

type AnalysisState = 'idle' | 'uploading' | 'analysing' | 'results' | 'no-detection' | 'error'

interface FindingResult { label: string; region: string; description: string }

const mockResult: FindingResult = {
  label: 'Suspected Distal Radius Fracture',
  region: 'Wrist — Distal Radius',
  description: 'A possible break near the end of the radius bone in the wrist area has been identified. This is one of the most common types of fractures.',
}

export default function Patient() {
  const [state, setState] = useState<AnalysisState>('idle')
  const [preview, setPreview] = useState<string | null>(null)
  const [fileName, setFileName] = useState('')
  const [dragActive, setDragActive] = useState(false)
  const inputRef = useRef<HTMLInputElement>(null)

  const handleFile = useCallback((file: File) => {
    if (!file.type.startsWith('image/')) return
    setFileName(file.name)
    const reader = new FileReader()
    reader.onload = (e) => setPreview(e.target?.result as string)
    reader.readAsDataURL(file)
    setState('idle')
  }, [])

  const handleDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault(); setDragActive(false)
    if (e.dataTransfer.files[0]) handleFile(e.dataTransfer.files[0])
  }, [handleFile])

  const handleAnalyse = () => {
    if (!preview) return
    setState('uploading')
    setTimeout(() => setState('analysing'), 800)
    setTimeout(() => setState('results'), 2500)
  }

  const reset = () => { setState('idle'); setPreview(null); setFileName('') }

  return (
    <div className="min-h-screen bg-gray-50">
      <div className="bg-gradient-to-br from-veyra-800 to-veyra-950 py-16 px-4">
        <div className="max-w-4xl mx-auto text-center">
          <div className="inline-flex items-center gap-2 px-4 py-1.5 rounded-full bg-white/10 border border-white/10 text-teal-300 text-sm mb-6">
            <Bone className="w-4 h-4" /> Veyra Patient
          </div>
          <h1 className="text-3xl sm:text-4xl font-bold text-white mb-3">Understand Your X-ray</h1>
          <p className="text-veyra-200 max-w-xl mx-auto">Upload your bone X-ray image and receive a plain-language explanation of possible findings.</p>
        </div>
      </div>

      <div className="max-w-4xl mx-auto px-4 -mt-6">
        <div className="bg-amber-50 border border-amber-200 rounded-xl p-4 flex items-start gap-3">
          <AlertTriangle className="w-5 h-5 text-amber-600 mt-0.5 shrink-0" />
          <div>
            <p className="text-sm font-semibold text-amber-800">Medical Limitation Notice</p>
            <p className="text-xs text-amber-700 mt-1 leading-relaxed">Veyra provides educational information only. It does not provide confirmed diagnoses or replace professional medical assessment. Always consult a qualified healthcare professional for medical advice.</p>
          </div>
        </div>
      </div>

      <div className="max-w-4xl mx-auto px-4 py-10">
        {state === 'idle' || state === 'uploading' || state === 'analysing' ? (
          <div className="space-y-6">
            <div className={`relative border-2 border-dashed rounded-2xl p-10 text-center transition-all ${dragActive ? 'border-veyra-500 bg-veyra-50' : preview ? 'border-teal-300 bg-teal-50/30' : 'border-gray-300 bg-white hover:border-veyra-400 hover:bg-veyra-50/30'}`}
              onDragOver={(e) => { e.preventDefault(); setDragActive(true) }} onDragLeave={() => setDragActive(false)} onDrop={handleDrop}>
              {preview ? (
                <div className="space-y-4">
                  <div className="relative inline-block">
                    <img src={preview} alt="X-ray preview" className="max-h-80 rounded-xl shadow-md mx-auto" />
                    <button onClick={reset} className="absolute -top-2 -right-2 w-7 h-7 bg-red-500 text-white rounded-full flex items-center justify-center shadow-md hover:bg-red-600"><X className="w-4 h-4" /></button>
                  </div>
                  <p className="text-sm text-gray-600">{fileName}</p>
                </div>
              ) : (
                <div className="space-y-4">
                  <div className="w-16 h-16 mx-auto bg-veyra-100 rounded-2xl flex items-center justify-center"><Upload className="w-8 h-8 text-veyra-500" /></div>
                  <div>
                    <p className="text-lg font-semibold text-gray-900">Upload your X-ray image</p>
                    <p className="text-sm text-gray-500 mt-1">Drag and drop or click to browse. JPG and PNG supported.</p>
                  </div>
                  <button onClick={() => inputRef.current?.click()} className="inline-flex items-center gap-2 px-5 py-2.5 bg-veyra-600 text-white text-sm font-semibold rounded-lg shadow-md hover:bg-veyra-700 transition-colors">
                    <ImageIcon className="w-4 h-4" /> Choose File
                  </button>
                </div>
              )}
              <input ref={inputRef} type="file" accept="image/jpeg,image/png" className="hidden" onChange={(e) => e.target.files?.[0] && handleFile(e.target.files[0])} />
            </div>

            {preview && state === 'idle' && (
              <button onClick={handleAnalyse} className="w-full flex items-center justify-center gap-2 py-3 bg-gradient-to-r from-teal-500 to-teal-600 text-white font-semibold rounded-xl shadow-lg hover:shadow-xl hover:from-teal-600 hover:to-teal-700 transition-all">
                Analyse X-ray <ArrowRight className="w-5 h-5" />
              </button>
            )}

            {(state === 'uploading' || state === 'analysing') && (
              <div className="bg-white rounded-2xl p-8 shadow-sm border border-gray-100 text-center space-y-4">
                <Loader2 className="w-10 h-10 text-veyra-500 mx-auto animate-spin" />
                <p className="text-lg font-semibold text-gray-900">{state === 'uploading' ? 'Uploading image…' : 'Analysing X-ray…'}</p>
                <p className="text-sm text-gray-500">This may take a few moments.</p>
              </div>
            )}
          </div>
        ) : state === 'results' ? (
          <div className="space-y-6 animate-fade-in">
            <div className="bg-white rounded-2xl shadow-sm border border-gray-100 overflow-hidden">
              <div className="p-4 border-b border-gray-100 flex items-center gap-2">
                <CheckCircle2 className="w-5 h-5 text-teal-500" />
                <h2 className="font-semibold text-gray-900">Analysis Complete</h2>
              </div>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-0 md:divide-x divide-gray-100">
                <div className="p-6 text-center">
                  <p className="text-xs font-medium text-gray-500 mb-3 uppercase tracking-wider">Original</p>
                  {preview && <img src={preview} alt="Original X-ray" className="max-h-64 rounded-lg mx-auto shadow-sm" />}
                </div>
                <div className="p-6 text-center">
                  <p className="text-xs font-medium text-gray-500 mb-3 uppercase tracking-wider">Annotated</p>
                  <div className="relative inline-block">
                    {preview && <img src={preview} alt="Annotated X-ray" className="max-h-64 rounded-lg mx-auto shadow-sm" />}
                    <div className="absolute top-[25%] left-[30%] w-[40%] h-[30%] border-2 border-teal-400 rounded-lg bg-teal-400/10" />
                    <div className="absolute top-[22%] left-[30%] bg-teal-500 text-white text-[10px] font-medium px-2 py-0.5 rounded-b-md">Suspected Fracture</div>
                  </div>
                </div>
              </div>
            </div>

            <div className="bg-white rounded-2xl shadow-sm border border-gray-100 p-6">
              <div className="flex items-start gap-4">
                <div className="w-12 h-12 rounded-xl bg-gradient-to-br from-veyra-500 to-veyra-600 flex items-center justify-center text-white shrink-0"><Info className="w-6 h-6" /></div>
                <div>
                  <h3 className="text-lg font-bold text-gray-900">{mockResult.label}</h3>
                  <p className="text-sm text-veyra-600 font-medium">{mockResult.region}</p>
                  <p className="text-sm text-gray-600 mt-2 leading-relaxed">{mockResult.description}</p>
                </div>
              </div>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <InfoCard icon={<HelpCircle className="w-5 h-5" />} title="What does this mean?" color="from-veyra-500 to-veyra-600" items={['A fracture is a break or crack in a bone.', 'The distal radius is the larger forearm bone near the wrist.', 'This type of fracture commonly occurs from falls onto an outstretched hand.']} />
              <InfoCard icon={<Activity className="w-5 h-5" />} title="Common symptoms" color="from-teal-500 to-teal-600" items={['Pain in the wrist area, especially with movement.', 'Swelling and tenderness around the wrist.', 'Difficulty gripping or rotating the forearm.', 'Visible deformity in some cases.']} />
              <InfoCard icon={<Heart className="w-5 h-5" />} title="General treatment approaches" color="from-amber-500 to-amber-600" items={['Immobilisation with a cast or splint.', 'Pain management under medical guidance.', 'Physiotherapy during recovery.', 'Surgery may be considered depending on severity.']} note="Appropriate treatment depends on clinical examination, fracture type, stability, displacement, patient history and other factors." />
              <InfoCard icon={<Stethoscope className="w-5 h-5" />} title="When to see a doctor" color="from-rose-500 to-rose-600" items={['If you experience persistent wrist pain after an injury.', 'If swelling does not reduce within a few days.', 'If you notice numbness, tingling or pale fingers.', 'Any suspected fracture should be assessed by a professional.']} />
            </div>

            <div className="bg-veyra-50 rounded-2xl p-6 border border-veyra-100">
              <h3 className="font-semibold text-gray-900 mb-3 flex items-center gap-2"><FileText className="w-5 h-5 text-veyra-600" /> Questions to ask your doctor</h3>
              <ul className="space-y-2 text-sm text-gray-700">
                {['What type of fracture do I have?', 'Will I need a cast, splint or surgery?', 'How long will recovery take?', 'When can I resume normal activities?', 'What exercises or physiotherapy will help?'].map((q) => (
                  <li key={q} className="flex items-start gap-2"><span className="text-veyra-500 mt-1">•</span>{q}</li>
                ))}
              </ul>
            </div>

            <div className="flex flex-wrap gap-3">
              <button className="inline-flex items-center gap-2 px-5 py-2.5 bg-veyra-600 text-white text-sm font-semibold rounded-lg shadow-md hover:bg-veyra-700 transition-colors"><Download className="w-4 h-4" /> Download Summary</button>
              <button onClick={reset} className="inline-flex items-center gap-2 px-5 py-2.5 bg-white text-gray-700 text-sm font-semibold rounded-lg border border-gray-300 shadow-sm hover:bg-gray-50 transition-colors"><RotateCcw className="w-4 h-4" /> Analyse Another</button>
            </div>

            <div className="bg-gray-100 rounded-xl p-4 flex items-start gap-3">
              <AlertTriangle className="w-5 h-5 text-gray-500 mt-0.5 shrink-0" />
              <p className="text-xs text-gray-500 leading-relaxed">These findings are AI-assisted candidate observations, not confirmed diagnoses. No confidence scores or probabilities are displayed. Always consult a qualified healthcare professional for clinical assessment, diagnosis and treatment decisions.</p>
            </div>
          </div>
        ) : null}
      </div>
    </div>
  )
}

function InfoCard({ icon, title, color, items, note }: { icon: React.ReactNode; title: string; color: string; items: string[]; note?: string }) {
  return (
    <div className="bg-white rounded-2xl shadow-sm border border-gray-100 p-5">
      <div className="flex items-center gap-2 mb-3">
        <div className={`w-8 h-8 rounded-lg bg-gradient-to-br ${color} flex items-center justify-center text-white`}>{icon}</div>
        <h4 className="font-semibold text-gray-900 text-sm">{title}</h4>
      </div>
      <ul className="space-y-2">
        {items.map((item) => (<li key={item} className="flex items-start gap-2 text-sm text-gray-600"><CheckCircle2 className="w-3.5 h-3.5 text-teal-500 mt-0.5 shrink-0" />{item}</li>))}
      </ul>
      {note && <p className="mt-3 text-xs text-gray-400 leading-relaxed border-t border-gray-100 pt-3">{note}</p>}
    </div>
  )
}
