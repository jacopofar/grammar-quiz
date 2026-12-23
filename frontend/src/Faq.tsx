function Faq() {

  return (
    <div className="ui segment">
      <h3 className="ui header">What is this?</h3>
      <p>This is a tool that allows you to exercise your grammar using sentences from <a href="https://tatoeba.org/">Tatoeba</a>.</p>
      <p>Using <a href="https://en.wikipedia.org/wiki/Spaced_repetition">Spaced Repetition</a> you can better memorize
      the grammar rules of a language, taking note on the cards regarding the reason for some word choice.</p>
      <h3 className="ui header">Where do the sentences come from and how can I reuse them?</h3>
      <p>Sentences come from <a href="https://tatoeba.org/">Tatoeba</a> and are contributed by its volunteers.
      Tatoeba&apos;s textual sentence data is made available primarily under the
      <a href="https://creativecommons.org/licenses/by/2.0/fr/">Creative Commons Attribution 2.0 France license (CC BY 2.0 FR)</a>.
      See <a href="https://tatoeba.org/en/terms_of_use#section-6">Tatoeba&apos;s Terms of Use</a> for license details and
      attribution requirements. If you reuse the sentences, please credit Tatoeba and its contributors.</p>
      <h3 className="ui header">How much does it cost?</h3>
      <p>It's free and open source, <a href="https://github.com/jacopofar/grammar-quiz">the code of the website</a> is publicly
      available under the MIT license.</p>
      <p>This is a project from the <a href="https://blog.tatoeba.org/2020/05/announcing-kodoeba-1.html">Kodoba</a> event</p>
      <h3 className="ui header">How are the questions generated?</h3>
      <p>The sentences from Tatoeba, around 13.8 millions at the moment (December 2026), are processed to extract the words statistically more likely to
         have a grammar role, and compared with multilingual data from <a href="https://en.wiktionary.org/wiki/Wiktionary:Main_Page">en.wiktionary</a> to detect and display the dictionary forms</p>
      <h3 className="ui header">Do I have to login?</h3>
      <p>No. But without logging in you cannot take custom notes on the sentences and the spaced repetition system
        cannot show you the sentences that were problematic to you in the past.</p>
      <h3 className="ui header">A sentence is wrong!</h3>
      <p>You can report wrong sentence with the report button, they will not be shown to you anymore.</p>
      <p>Notice that sentences are written by many people, and sometimes there are more than one correct translations.</p>
      <h3 className="ui header">How can I contribute?</h3>
      <p>You can <a href="https://github.com/jacopofar/grammar-quiz">contribute to the code or report bugs</a>,
        and you can contribute to Tatoeba by translating sentences, in particular if your first language is rare.
      </p>
      <h3 className="ui header">What do you do with my data?</h3>
       <p>Your personal data (email and credentials) is used only to provide access to the app and not shared with anyone.</p>
       <p>In the future it's possible that the language data will be made public, for example to show which words are more
         often confused with others. If this happens, this data will not include your personal information.</p>
    </div>
  )
}

export default Faq
