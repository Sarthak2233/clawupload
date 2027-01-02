import { Link } from "react-router-dom";
import { NewChannelSetupPanel } from "../components/NewChannelSetupPanel";
import { RunPodSecretsCard } from "../components/RunPodSecretsCard";
import { YoutubeConnectPanel } from "../components/YoutubeConnectPanel";
import { useChannel } from "../state/channel";

export function SecretsScreen() {
  const { active } = useChannel();
  return (
    <section className="stack" aria-labelledby="secrets-heading">
      <div className="page-header">
        <div className="page-header__copy">
          <h1 id="secrets-heading">Secrets &amp; Channels</h1>
          <p className="muted">
            Isolated per-channel credential folders under{" "}
            <code>output/channels/&lt;CHANNEL&gt;/</code>. Raw keys are never sent back to the UI.
          </p>
        </div>
        <Link className="btn btn--ghost" to="/guide#setup-channel">
          Setup Walkthrough
        </Link>
      </div>

      <ol className="stepper" aria-label="Channel setup order">
        <li className="stepper__item stepper__item--active">1. Create channel folder</li>
        <li className="stepper__item">2. Upload OAuth client JSON</li>
        <li className="stepper__item">3. Connect YouTube account</li>
        <li className="stepper__item">4. Save OpenRouter &amp; env overrides</li>
      </ol>

      <YoutubeConnectPanel channel={active} />
      <RunPodSecretsCard channel={active} />
      <NewChannelSetupPanel />
    </section>
  );
}
