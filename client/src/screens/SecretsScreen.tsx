import { NewChannelSetupPanel } from "../components/NewChannelSetupPanel";
import { YoutubeConnectPanel } from "../components/YoutubeConnectPanel";
import { useChannel } from "../state/channel";

export function SecretsScreen() {
  const { active } = useChannel();
  return (
    <section className="stack" aria-labelledby="secrets-heading">
      <div className="panel">
        <h1 id="secrets-heading">Secrets &amp; channels</h1>
        <p className="muted">
          Single place to create channels, upload OAuth client files, connect YouTube, save OpenRouter
          keys, and manage optional <code>env.json</code> overrides under{" "}
          <code>output/channels/&lt;CHANNEL&gt;/</code>.
        </p>
      </div>
      <YoutubeConnectPanel channel={active} />
      <NewChannelSetupPanel />
    </section>
  );
}
