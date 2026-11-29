import { ActionLink, PageHead, Kicker } from '../components/Instrument'
export default function About() {
  return (
    <>
      <PageHead
        code="V / 05"
        label="Project notes"
        title="Behind the instrument."
        description="What the research workspace does, what it stores, and where its limits are."
      />
      <div className="paper">
        <div className="wrap reading-grid">
          <aside>
            <Kicker index="INDEX">On this page</Kicker>
            <nav className="contents" aria-label="Project notes sections">
              <a href="#research-use">01 · Research limits</a>
              <a href="#data-handling">02 · Data handling</a>
              <a href="#credits">03 · Credits</a>
            </nav>
          </aside>
          <div className="prose">
            <section id="research-use" tabIndex={-1}>
              <Kicker index="01">Research limits</Kicker>
              <h2>A research aid, not a diagnosis.</h2>
              <p>
                Model flags, scores and estimated boxes are not clinical findings. A negative result
                does not rule out injury. A qualified clinician must interpret the original imaging
                in context.
              </p>
            </section>
            <section id="data-handling" tabIndex={-1}>
              <Kicker index="02">Data handling</Kicker>
              <h2>Know what is saved.</h2>
              <p>
                Only authorized operators may submit de-identified research PNG or JPEG files.
                Remove identifiers from both the pixels and the metadata. A successful submission
                stores the original image privately and saves a linked report in the workspace
                database.
              </p>
              <p>
                Recent reports are scoped to the operator. Opening one reads the stored report; it
                does not call the model again. Explanations are local by default. When explicitly
                enabled and selected for a run, only a sanitized structured prediction—not the image
                or identifiers—is sent to the external explanation provider.
              </p>
              <p>
                Only your decorative-motion preference is saved in this browser by the interface.
                Downloads you choose to export remain on your device.
              </p>
            </section>
            <section id="credits" tabIndex={-1}>
              <Kicker index="03">Credits</Kicker>
              <h2>Team Infinite Loop.</h2>
              <p>
                Ojaswini (team lead), Palak Chandel, Sanyam Aggarwal and Adarsh Bhardwaj. Built for
                the 13th Protocol Hackathon with Voyager Coding Club, KCC ITM.
              </p>
              <ActionLink to="/">Back to overview</ActionLink>
            </section>
          </div>
        </div>
      </div>
    </>
  )
}
