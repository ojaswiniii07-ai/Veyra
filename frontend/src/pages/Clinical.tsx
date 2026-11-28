import { useState, useRef, useCallback } from 'react'
import {
  Stethoscope, Upload, Image as ImageIcon, X, Loader2, CheckCircle2, XCircle, HelpCircle,
  FileText, Search, BookOpen, Download, RotateCcw, Bone, Clock, Edit3, AlertTriangle,
} from 'lucide-react'

type ViewState = 'upload' | 'processing' | 'review'
type FindingStatus = 'pending' | 'confirmed' | 'rejected' | 'corrected' | 'uncertain'

interface Finding { id: number; label: string; region: string; status: FindingStatus }

const statusConfig: Record<FindingStatus, { label: string; color: string; icon: React.ReactNode }> = {
  pending: { label: 'Pending Review', color: 'bg-gray-100 text-gray-700', icon: <Clock className="w-3.5 h-3.5" /> },
  confirmed: { label: 'Confirmed', color: 'bg-emerald-100 text-emerald-700', icon: <CheckCircle2 className="w-3.5 h-3.5" /> },
  rejected: { label: 'Rejected', color: 'bg-rose-100 text-rose-700', icon: <XCircle className="w-3.5 h-3.5" /> },
  corrected: { label: 'Corrected', color: 'bg-amber-100 text-amber-700', icon: <Edit3 className="w-3.5 h-3.5" /> },
  uncertain: { label: 'Uncertain', color: 'bg-veyra-100 text-veyra-700', icon: <HelpCircle className="w-3.5 h-3.5" /> },
}

const mockLiterature = [
  { title: 'Distal Radius Fractures: Current Concepts', source: 'Journal of Bone & Joint Surgery', year: 2023 },
  { title: 'Management of Acute Distal Radius Fractures', source: 'Clinical Orthopaedics and Related Research', year: 2022 },
  { title: 'AO Principles of Fracture Management', source: 'AO Foundation', year: 2018 },
]

export default function Clinical() {
  const [view, setView] = useState<ViewState>('upload')
  const [preview, setPreview] = useState<string | null>(null)
  const [fileName, setFileName] = useState('')
  const [dragActive, setDragActive] = useState(false)
  const inputRef = useRef<HTMLInputElement>(null)
  const [findings, setFindings] = useState<Finding[]>([])
  const [reportText, setReportText] = useState('')
  const [litSearch, setLitSearch] = useState('')
  const [selectedPanel, setSelectedPanel] = useState<'findings' | 'literature' | 'report'>('findings')

  const handleFile = useCallback((file: File) => {
    if (!file.type.startsWith('image/')) return
    setFileName(file.name)
    const reader = new FileReader()
    reader.onload = (e) => setPreview(e.target?.result as string)
    reader.readAsDataURL(file)
    setView('upload')
  }, [])

  const handleDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault(); setDragActive(false)
    if (e.dataTransfer.files[0]) handleFile(e.dataTransfer.files[0])
  }, [handleFile])

  const handleProcess = () => {
    if (!preview) return
    setView('processing')
    setTimeout(() => {
      setFindings([
        { id: 1, label: 'Suspected Distal Radius Fracture', region: 'Wrist — Distal Radius', status: 'pending' },
        { id: 2, label: 'Possible Ulnar Styloid Avulsion', region: 'Wrist — Ulnar Styloid', status: 'pending' },
      ])
      setReportText(`AI-Assisted Analysis Report\nDate: ${new Date().toLocaleDateString()}\nImage: ${fileName}\n\nCandidate Findings:\n1. Suspected distal radius fracture — wrist region\n2. Possible ulnar styloid avulsion — wrist region\n\nClinical Correlation:\n[Add clinical notes here]\n\nReviewed by: _______________\nSignature: _______________`)
      setView('review')
    }, 2000)
  }

  const updateFindingStatus = (id: number, status: FindingStatus) => setFindings((p) => p.map((f) => (f.id === id ? { ...f, status } : f)))
  const reset = () => { setView('upload'); setPreview(null); setFileName(''); setFindings([]); setReportText('') }

  const panels: { id: 'findings' | 'literature' | 'report'; label: string; icon: React.ReactNode }[] = [
    { id: 'findings', label: 'Findings', icon: <Bone className="w-4 h-4" /> },
    { id: 'literature', label: 'Literature', icon: <BookOpen className="w-4 h-4" /> },
    { id: 'report', label: 'Report', icon: <FileText className="w-4 h-4" /> },
  ]

  return (
    <div className="min-h-screen bg-gray-50">
      <div className="bg-gradient-to-br from-gray-800 to-gray-950 py-12 px-4">
        <div className="max-w-6xl mx-auto text-center">
          <div className="inline-flex items-center gap-2 px-4 py-1.5 rounded-full bg-white/10 border border-white/10 text-amber-300 text-sm mb-6">
            <Stethoscope className="w-4 h-4" /> Veyra Clinical
          </div>
          <h1 className="text-3xl sm:text-4xl font-bold text-white mb-3">Professional Workspace</h1>
          <p className="text-gray-300 max-w-xl mx-auto">AI-assisted X-ray analysis, finding review and report generation for qualified healthcare professionals.</p>
        </div>
      </div>

      <div className="max-w-6xl mx-auto px-4 -mt-5">
        <div className="bg-amber-50 border border-amber-200 rounded-xl p-3 flex items-center gap-3">
          <AlertTriangle className="w-5 h-5 text-amber-600 shrink-0" />
          <p className="text-xs text-amber-700"><span className="font-semibold">Authorised access only.</span> This workspace is intended for qualified healthcare professionals. Clinicians retain full responsibility for clinical interpretation.</p>
        </div>
      </div>

      <div className="max-w-6xl mx-auto px-4 py-8">
        {view === 'upload' && (
          <div className="max-w-2xl mx-auto space-y-6 animate-fade-in">
            <div className={`border-2 border-dashed rounded-2xl p-10 text-center transition-all ${dragActive ? 'border-veyra-500 bg-veyra-50' : preview ? 'border-teal-300 bg-teal-50/30' : 'border-gray-300 bg-white hover:border-gray-400'}`}
              onDragOver={(e) => { e.preventDefault(); setDragActive(true) }} onDragLeave={() => setDragActive(false)} onDrop={handleDrop}>
              {preview ? (
                <div className="space-y-4">
                  <div className="relative inline-block">
                    <img src={preview} alt="X-ray" className="max-h-72 rounded-xl shadow-md mx-auto" />
                    <button onClick={reset} className="absolute -top-2 -right-2 w-7 h-7 bg-red-500 text-white rounded-full flex items-center justify-center shadow-md hover:bg-red-600"><X className="w-4 h-4" /></button>
                  </div>
                  <p className="text-sm text-gray-600">{fileName}</p>
                </div>
              ) : (
                <div className="space-y-4">
                  <div className="w-16 h-16 mx-auto bg-gray-100 rounded-2xl flex items-center justify-center"><Upload className="w-8 h-8 text-gray-400" /></div>
                  <div><p className="text-lg font-semibold text-gray-900">Upload X-ray for review</p><p className="text-sm text-gray-500 mt-1">Drag and drop or click to browse. JPG and PNG supported.</p></div>
                  <button onClick={() => inputRef.current?.click()} className="inline-flex items-center gap-2 px-5 py-2.5 bg-gray-800 text-white text-sm font-semibold rounded-lg shadow-md hover:bg-gray-900 transition-colors"><ImageIcon className="w-4 h-4" /> Choose File</button>
                </div>
              )}
              <input ref={inputRef} type="file" accept="image/jpeg,image/png" className="hidden" onChange={(e) => e.target.files?.[0] && handleFile(e.target.files[0])} />
            </div>
            {preview && (
              <button onClick={handleProcess} className="w-full flex items-center justify-center gap-2 py-3 bg-gradient-to-r from-gray-800 to-gray-900 text-white font-semibold rounded-xl shadow-lg hover:shadow-xl transition-all">
                Process Image <Stethoscope className="w-5 h-5" />
              </button>
            )}
          </div>
        )}

        {view === 'processing' && (
          <div className="max-w-md mx-auto text-center py-20 animate-fade-in">
            <Loader2 className="w-12 h-12 text-gray-600 mx-auto animate-spin mb-6" />
            <p className="text-lg font-semibold text-gray-900">Processing X-ray…</p>
            <p className="text-sm text-gray-500 mt-2">Running AI analysis and localisation.</p>
          </div>
        )}

        {view === 'review' && (
          <div className="animate-fade-in space-y-6">
            <div className="grid grid-cols-1 lg:grid-cols-5 gap-6">
              <div className="lg:col-span-3 space-y-4">
                <div className="bg-white rounded-2xl shadow-sm border border-gray-100 overflow-hidden">
                  <div className="p-4 border-b border-gray-100 flex items-center justify-between">
                    <div className="flex items-center gap-2"><CheckCircle2 className="w-5 h-5 text-teal-500" /><h2 className="font-semibold text-gray-900 text-sm">Image Analysis</h2></div>
                    <span className="text-xs text-gray-400">{fileName}</span>
                  </div>
                  <div className="grid grid-cols-2 divide-x divide-gray-100">
                    <div className="p-4 text-center">
                      <p className="text-[10px] font-medium text-gray-500 mb-2 uppercase tracking-widest">Original</p>
                      {preview && <img src={preview} alt="Original" className="max-h-56 rounded-lg mx-auto" />}
                    </div>
                    <div className="p-4 text-center">
                      <p className="text-[10px] font-medium text-gray-500 mb-2 uppercase tracking-widest">Annotated</p>
                      <div className="relative inline-block">
                        {preview && <img src={preview} alt="Annotated" className="max-h-56 rounded-lg mx-auto" />}
                        <div className="absolute top-[20%] left-[25%] w-[45%] h-[35%] border-2 border-amber-400 rounded-lg bg-amber-400/10" />
                        <div className="absolute top-[17%] left-[25%] bg-amber-500 text-white text-[9px] font-medium px-2 py-0.5 rounded-b">Finding 1</div>
                        <div className="absolute top-[55%] left-[50%] w-[25%] h-[20%] border-2 border-teal-400 rounded-lg bg-teal-400/10" />
                        <div className="absolute top-[52%] left-[50%] bg-teal-500 text-white text-[9px] font-medium px-2 py-0.5 rounded-b">Finding 2</div>
                      </div>
                    </div>
                  </div>
                </div>
              </div>

              <div className="lg:col-span-2 space-y-4">
                <div className="flex gap-1 p-1 bg-white rounded-xl shadow-sm border border-gray-100">
                  {panels.map((p) => (
                    <button key={p.id} onClick={() => setSelectedPanel(p.id)}
                      className={`flex-1 flex items-center justify-center gap-1.5 px-3 py-2 rounded-lg text-xs font-medium transition-all ${selectedPanel === p.id ? 'bg-gray-800 text-white shadow-md' : 'text-gray-500 hover:bg-gray-100'}`}>
                      {p.icon} {p.label}
                    </button>
                  ))}
                </div>

                {selectedPanel === 'findings' && (
                  <div className="bg-white rounded-2xl shadow-sm border border-gray-100 p-4 space-y-3">
                    <h3 className="text-sm font-semibold text-gray-900">Candidate Findings</h3>
                    {findings.map((f) => (
                      <div key={f.id} className="border border-gray-200 rounded-xl p-3 space-y-2">
                        <div className="flex items-start justify-between">
                          <div><p className="text-sm font-semibold text-gray-900">{f.label}</p><p className="text-xs text-gray-500">{f.region}</p></div>
                          <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-medium ${statusConfig[f.status].color}`}>{statusConfig[f.status].icon}{statusConfig[f.status].label}</span>
                        </div>
                        <div className="flex flex-wrap gap-1">
                          {(['confirmed','rejected','corrected','uncertain'] as FindingStatus[]).map((s) => (
                            <button key={s} onClick={() => updateFindingStatus(f.id, s)}
                              className={`px-2 py-1 rounded text-[10px] font-medium border transition-colors ${f.status === s ? statusConfig[s].color + ' border-transparent' : 'border-gray-200 text-gray-500 hover:bg-gray-50'}`}>{statusConfig[s].label}</button>
                          ))}
                        </div>
                      </div>
                    ))}
                  </div>
                )}

                {selectedPanel === 'literature' && (
                  <div className="bg-white rounded-2xl shadow-sm border border-gray-100 p-4 space-y-3">
                    <h3 className="text-sm font-semibold text-gray-900">Medical Literature</h3>
                    <div className="relative">
                      <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-gray-400" />
                      <input type="text" value={litSearch} onChange={(e) => setLitSearch(e.target.value)} placeholder="Search literature…"
                        className="w-full pl-9 pr-3 py-2 border border-gray-200 rounded-lg text-xs focus:outline-none focus:ring-2 focus:ring-gray-400" />
                    </div>
                    {mockLiterature.map((lit) => (
                      <div key={lit.title} className="p-3 bg-gray-50 rounded-lg hover:bg-gray-100 cursor-pointer transition-colors">
                        <p className="text-xs font-semibold text-gray-900">{lit.title}</p>
                        <p className="text-[10px] text-gray-500 mt-0.5">{lit.source} • {lit.year}</p>
                      </div>
                    ))}
                  </div>
                )}

                {selectedPanel === 'report' && (
                  <div className="bg-white rounded-2xl shadow-sm border border-gray-100 p-4 space-y-3">
                    <div className="flex items-center justify-between"><h3 className="text-sm font-semibold text-gray-900">Analysis Report</h3><span className="text-[10px] text-gray-400">Editable</span></div>
                    <textarea value={reportText} onChange={(e) => setReportText(e.target.value)}
                      className="w-full h-64 p-3 border border-gray-200 rounded-lg text-xs font-mono text-gray-700 resize-none focus:outline-none focus:ring-2 focus:ring-gray-400" />
                  </div>
                )}
              </div>
            </div>

            <div className="flex flex-wrap gap-3">
              <button className="inline-flex items-center gap-2 px-5 py-2.5 bg-gray-800 text-white text-sm font-semibold rounded-lg shadow-md hover:bg-gray-900 transition-colors"><Download className="w-4 h-4" /> Export Report</button>
              <button className="inline-flex items-center gap-2 px-5 py-2.5 bg-white text-gray-700 text-sm font-semibold rounded-lg border border-gray-300 shadow-sm hover:bg-gray-50 transition-colors"><Download className="w-4 h-4" /> Export Annotated Image</button>
              <button onClick={reset} className="inline-flex items-center gap-2 px-5 py-2.5 bg-white text-gray-700 text-sm font-semibold rounded-lg border border-gray-300 shadow-sm hover:bg-gray-50 transition-colors"><RotateCcw className="w-4 h-4" /> New Analysis</button>
            </div>

            <div className="bg-gray-100 rounded-xl p-4 flex items-start gap-3">
              <AlertTriangle className="w-5 h-5 text-gray-500 mt-0.5 shrink-0" />
              <p className="text-xs text-gray-500 leading-relaxed">All candidate findings are presented for independent professional review. No confidence scores or probability indicators are displayed. The clinician retains full responsibility for interpretation and clinical decision-making.</p>
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
