import { PageHead, Kicker, ActionLink } from '../components/Instrument'
export default function PatientGuide() {
  return (
    <>
      <PageHead
        code="V / 03"
        label="Patient guide"
        title="Understanding an X-ray report"
        description="A reading guide, not a place to upload an image. Start with the report from your clinician, not an automated flag."
      />
      <div className="paper">
        <div className="wrap reading-grid">
          <aside>
            <Kicker index="FIELD NOTE">Patient education</Kicker>
            <p className="aside-note">
              No personal X-rays, private records or diagnoses are available on this page.
            </p>
            <ActionLink to="/academy">Explore the academy</ActionLink>
          </aside>
          <div className="prose">
            <section>
              <Kicker index="01">Reading the report</Kicker>
              <h2>Start with the impression.</h2>
              <p>
                The <strong>findings</strong> describe what the radiologist saw. The{' '}
                <strong>impression</strong> summarizes what those observations may mean. Your
                clinician connects them to your symptoms and examination.
              </p>
            </section>
            <section>
              <Kicker index="02">Common terms</Kicker>
              <h2>Language you might see.</h2>
              {[
                [
                  'What does “alignment” mean?',
                  'Alignment describes how bones sit in relation to one another.',
                ],
                [
                  'What is a “view”?',
                  'A view is an image taken from a particular angle. A clinician may need more than one view to interpret an area.',
                ],
                [
                  'What does a model flag mean?',
                  'A flag is an automated research signal, not a diagnosis. A negative model result does not rule out injury.',
                ],
              ].map(([q, a]) => (
                <details className="disclosure" key={q}>
                  <summary>{q}</summary>
                  <p>{a}</p>
                </details>
              ))}
            </section>
            <section>
              <Kicker index="03">At your appointment</Kicker>
              <h2>Questions worth bringing.</h2>
              <ul className="numbered-list">
                <li>What did the radiologist see on my X-ray?</li>
                <li>How does that fit with my symptoms and examination?</li>
                <li>What follow-up, if any, do you recommend?</li>
              </ul>
            </section>
          </div>
        </div>
      </div>
    </>
  )
}
