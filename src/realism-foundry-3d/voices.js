// Metadata only. A host supplies its own base URL and loads one MP3 when needed.
// The text is a transcript, never a request to synthesise speech or clone a speaker.
const sound = {
  source: 'OpenAI Sound', filterHz: 82, recording: 'Original fictional Swedish dialogue, trimmed and levelled'
}
const piper = {
  source: 'KBLab Piper sv_SE-nst-medium', filterHz: 82, compressionRatio: 2,
  noiseScale: .49, noiseWidth: .43, lengthScale: .96, sentenceSilence: .15
}

function voice(id, description, recipe, lines) {
  const module = 'voice' + id.split('-').map(part => part[0].toUpperCase() + part.slice(1)).join('')
  const takes = lines.map(([line, text, bytes, sha256, lufs, peakDbtp]) => ({
    id: line, text, file: `${id}-${line}.mp3`, bytes, sha256, lufs, peakDbtp
  }))
  // Empty overrides keep the recorded performance with the voicePlayer defaults.
  return { id, module, description, recipe, settings: {}, language: 'sv-SE', licence: 'MIT', takes }
}

export const voices = [
  voice('sv-f1', 'Light, lilting woman', sound, [
    ['hi', 'Nämen, hej!', 18284, '2273be12f28a154fdcb387d7fdaa1ae86dd65aa9673fab86b3208cb44ad7ee77', -19.4, -8.9],
    ['hello', 'Åh, där är du ju!', 17900, 'e35d506a482560879d06fa91aec02745e8aaad8ea3944079e3d916b16ab60ba0', -19.4, -1.4],
    ['welcome', 'Kom och sätt dig här.', 17516, 'a5965368f4c7d461a0772ba1ec4ad7a5073e1dfdcb29aeb2a71d286dff02eb19', -19.4, -1.0],
    ['cheers', 'Skål på dig!', 16556, 'ebe4757ec85a6bb645f75634198bf9ced0ba6f55f0a35f2aaffba551f0573114', -19.5, 0.8],
    ['thanks', 'Tack så mycket!', 16365, 'f75049375ee5e0168aaefdeadc1a511111e91f44eca6f96685a0f888685ecf7d', -19.0, -3.0],
    ['laugh', '[skratt]', 12909, 'a38e3d4349b528522c0ff4997f83156bb87374e3396848a297a5fdbd7fc43e9d', -19.6, -1.7],
    ['ouch', 'Aj!', 9261, 'b18bb724c2d7d553a2eaf7df1a0787cc6945688b656747fd2fa4a3185dfc570e', -19.0, -2.1],
    ['bye', 'Hej då, vi ses snart!', 20397, '1d3b6541285d5a94bb221bebc99de26d4fbe6a4e594c8491fea55561dc2cb0f9', -19.0, -2.5]
  ]),
  voice('sv-f2', 'Bright, welcoming woman', sound, [
    ['hi', 'Hejsan!', 13656, '27c3a767037ad9cacb4d84addf1f3a8e8a2357b10ea1834f60b03307ab3b33f7', -19.6, -2.6],
    ['hello', 'Hej, vad kul att se dig!', 17499, 'ce0e9046c8f39ce1a77c58f8c5db19571cb0f542a167f561da14f62daa74689b', -20.0, -4.0],
    ['welcome', 'Vad roligt att du kom!', 17516, '8aed21c7ff85c9bac1ec57f6665c4b67b94c842307c21b404120ae0550d15da0', -19.4, -2.0],
    ['cheers', 'Skål för dig!', 18284, '9854a896b12510ad92efc8ad444d852668a35ad3cc381eea8961a887dee343cc', -19.4, -5.4],
    ['thanks', 'Tack så mycket för idag!', 19245, 'bd34d5bff6a9aed99390be52f585e5cc019550fc6fb7dd224658ff4e7844a5c3', -19.0, -4.5],
    ['bye', 'Hej då, vi ses!', 15597, 'b9b65ab1b23b6bdb419891db7cb3560216a045594e4c9bf7efb3bfc5c9f1a0f8', -19.0, -5.2],
    ['laugh', '[skratt]', 12717, '8ab76f1cf6b6dd6fb7f032c00078d073089ea8fca4ad51bbcf63bdc9c79f0c0b', -19.0, -2.8],
    ['ouch', 'Aj!', 10605, '4e685b795b0e5ed224fbf092b6b7f7af82aad7717c99bb03078ac293c3bab105', -19.0, -4.6],
    ['cry', '[snyftningar]', 18861, 'ef892a40e73ce2d8ae19d4519c371f45641235addd05ecfcc399cbba91eaf72b', -19.1, -1.7]
  ]),
  voice('sv-f3', 'Clear, lively woman', sound, [
    ['hi', 'God dag, god dag!', 16556, 'e9d4bf6fc0aa560d58a59877f823c86297f7263111dbbcc463e54a10a6770771', -19.4, -4.2],
    ['hello', 'Hur är läget med dig?', 17516, '96448d77772a8583c9ea8af249fcc0403c6442aefbdb4d8188139426fbd618ca', -19.4, -5.6],
    ['welcome', 'Här finns det plats.', 17516, '8e6103e4ba072c6f21d90b907da73fd11f7ae1350ecf86fd7e2277372a028ea9', -19.4, -4.2],
    ['cheers', 'En liten skål!', 14636, '64bcac7bb840ff8ef7ce1b45bdb563224560e12c009bab9fd489cc01c78cac2b', -19.4, -6.6],
    ['thanks', 'Tack så mycket!', 12141, 'ae180873b9d5cb56cc5ca9f96e455ec0ef598856fd864ea462794f77836a5953', -19.0, -5.5]
  ]),
  voice('sv-f4', 'Soft-spoken woman', sound, [
    ['hi', 'Men se där!', 10412, '96e8f54a7e7470770b5719abc9092f5ca304f9f5d1b84a055ec5be546f50cf44', -19.3, -2.6],
    ['hello', 'Det var länge sen.', 17324, 'e307ef5bc90b51ea5ad6ea1e40bd47798f0130875e1997cab1709bb342071bc9', -19.4, -0.9],
    ['welcome', 'Så trevligt med sällskap.', 17708, '962ac6aedc041cc63a3a4239bd9024d329e03a18b2727690eaec2ff29050b25c', -19.4, -3.1],
    ['cheers', 'Ha en fin kväll!', 15596, '09698f30a3797b3cea69e61a5e6791eef70f1fcfde87b7a290f4c22bee4df28f', -19.4, -3.0],
    ['thanks', 'Tack så mycket!', 16557, 'd50e57d8a14a6090ba30791d292a1c217331f99bc4ce4039db28069b7da3f0a0', -19.0, -1.8],
    ['laugh', '[skratt]', 7149, '3aeb195b4c499c7875c7610616df3f6af65625e08e43a0fbe57061851f50b75e', -20.7, -1.5],
    ['ouch', 'Aj!', 10029, '8c23e0b373e205b6ede6911dad1a9ce90c17e2c599a253c4f319c3470d088f50', -19.0, -2.8]
  ]),
  voice('sv-m1', 'Upbeat, resonant man', sound, [
    ['hi', 'Tjenare! Hur är det?', 18476, '2d2f7bdac86137e814e2c9bdaf89d5d28ad0ce4e3c868ac83b0e6b04997d3ea5', -19.4, -0.5],
    ['hello', 'Kul att du hittade hit!', 18092, '2e0b92c1af0e82cb16da43464cce0f9ed56287f51ec3c22a8ce51b3ef3b035b3', -19.4, -2.3],
    ['welcome', 'Häng med oss en stund.', 17708, '593608d0be7b365e3d7f2081ddd694c23b07c11fe2c1b2f772d41651c18846a1', -19.4, -1.2],
    ['cheers', 'Skål allihopa!', 18476, '581d0944b99a511c77631a569d8037ce8ece08cbba26efc874631afc3abca5e3', -19.4, -4.8],
    ['thanks', 'Tack så mycket!', 13101, 'e2b38871d2f86a28aa18a76701877e466a5aa63fa83715bd8f21c32e39ab3103', -19.0, -4.8],
    ['ouch', 'Aj!', 10029, 'fa483e6456fc7fc42fa8df617effc38851b6c98cb57de70a70c398cfc3b201a0', -19.0, -5.5],
    ['bye', 'Hej då, vi ses snart!', 19245, '4f7fbc00de072f9f65135c225cdacc0d4fc2526697960d05553d9385c6528a2a', -19.0, -1.9]
  ]),
  voice('sv-m2', 'Warm, unhurried man', sound, [
    ['hi', 'Hallå där!', 16940, '76cd69ec7458739f5a1614e5a6be4fbde71d220e777bf0474d0bfa541748d7b2', -19.4, -3.3],
    ['hello', 'Hur har du haft det?', 16940, '46163e22515f0bdd3119faf3dbdeae3e658f2fa2588052bc7dab8e56ffed310c', -19.4, -3.7],
    ['welcome', 'Slå dig ner en stund.', 17516, 'cb59b0aa6de8e18135504532b0b408150fa5b51fe35a4c0069c4440a3509faa0', -19.4, -2.3],
    ['cheers', 'Skål för kvällen!', 16556, '931698e6ce6a2d1e5678660ee228189629d9c2ddb6713ea659d38feb322bb1b1', -19.4, -2.5]
  ]),
  voice('sv-m3', 'Man with a measured greeting', sound, [
    ['hi', 'God afton!', 10412, 'ed90d5e901c52e037bd2d7e1c6180b2fe20a9211723114bb1fc2d820da22dfb2', -19.4, -5.2],
    ['hello', 'Jaså, du är också här!', 17900, '2e0940eccc2e815f4fe6efe378fff4ab1cb38f8812a884cc0b560b1ade4ea483', -19.4, -3.4],
    ['welcome', 'Välkommen till gänget!', 17516, '55f22456ca6f82082cff949f38f2645d0a49d0c393510717b8617a1444773370', -19.4, -1.3],
    ['cheers', 'Skål för oss!', 17516, 'ba284edabed9d14376dd8b53a81b80238339de0a114d34099fe13e13e8c74376', -19.4, -3.8],
    ['bye', 'Hej då, vi ses snart!', 20013, '7217a85152bf301e161d32cc516a8f27521de5272de28b220487f9eb4f18bde7', -19.9, -1.8]
  ]),
  voice('sv-m4', 'Brisk, conversational man', sound, [
    ['hi', 'Hej!', 6188, '112b4b9a51f3dc0d275c8ce58989fe60c5afcd4df22ad5e1dc27995ea2c1025a', -20.3, -2.3],
    ['hello', 'Tjena, vad kul att se dig!', 13292, '8199e3dddd5eb01a32e6bbac0364cc2460c01c90880de4b52663d69e75ade4bd', -20.3, -5.3],
    ['welcome', 'Du kom ju precis i tid.', 17900, '67882768e857778af04b8e5f6af7062e7bf433a2d48adaf7fc769265c18c02d9', -19.4, -5.7],
    ['cheers', 'Hörru, skål!', 17324, '5b464e156906ac51cc760d386b1deace275cf78f95accc680d71ddfc7d49788f', -19.4, -2.9],
    ['bye', 'Hej då, vi hörs imorgon.', 15213, 'c151acdbe8d39b5fcd3e9ac32a40ba55cfd8d22dc5f1a3811bf081115f07d7db', -19.0, -4.0]
  ]),
  voice('sv-m5', 'Quiet, low-pitched man', sound, [
    ['cheers', 'Skål!', 12106, '67ff9dd2acc0da8818990aa5a681e36150ff8cd369207bf73897391681fd77bc', -18.5, -4.4],
    ['ask', 'Vill du ha min rekommendation?', 16748, 'f6c57b66abf5fa0771db28769d5873775ca499ea3447c2f1621a8a89a9ab5d46', -19.4, -1.1],
    ['like', 'Den här tyckte jag var riktigt bra.', 17708, 'e997b822f067306b5ef72bea285e00b25e139a2187ce008514669bfe0b8c03a8', -21.6, 0.5],
    ['try', 'Den här får du inte missa!', 17708, '15cb82b087fb86e19f2e0bd1b4a957e3e7c6709bd39257126e90e4d1aeabd0b1', -20.7, 0.5],
    ['hi', 'Hej! Vad kul att se dig.', 16749, '28ed995b42168a3c64809ecbc98d5f61b7dc29db4b8b39205346a860189d14a7', -18.9, -2.0],
    ['bye', 'Hej då, vi ses snart igen.', 17517, '390894c4015c9e50d140c5d28ab72cf36feb37a9c3bd9f1b80eab1034ad6c644', -19.0, -1.7],
    ['thanks', 'Tack så mycket.', 14637, '3f8e7f4b03d068ea2b3ae47f764eaf556c8547a4c06cb81a412c237833eb693d', -20.9, -1.1],
    ['laugh', '[skratt]', 7917, '00e74f68ef2faa1734577c5d58f46ebdfb704c5d2673c185c854a6aad8f41fb6', -19.0, -2.7],
    ['ouch', 'Aj!', 10413, '651524e5d5e53d3807842aab2e5c443b473cabd5ec49a4a00e38d65270262112', -19.0, -4.1]
  ]),
  voice('sv-host', 'Courteous Swedish host', piper, [
    ['hi', 'Hej!', 5996, '77cc35bc2a3f3aa125aab46e00152f03fa7db1ef98a6ea8b156d2160e1d2d183', -19.0, -4.0],
    ['evening', 'God kväll!', 9836, 'd6aa7c418e8a8d4d1a6104e24932b53e503ea6b4af51e685ccfefd1dbbf61367', -18.8, -2.8],
    ['welcome', 'Välkommen!', 9452, '4838158c6a004282e71aea8813f0ec1d21ae13c137366a1233f1462c9ad55e54', -19.0, -3.7],
    ['here', 'Varsågod.', 8300, '3a72869c9b91faa2760b9baba49093b116b9994fa40048e8a6f686f38e18045b', -19.0, -3.7],
    ['served', 'Varsågod!', 8492, 'eb478340d50cc3896d5c52f230b0fdb870aff74de96ae7ed3217ddb4e4386af0', -19.0, -3.5],
    ['greet', 'Välkommen!', 9644, 'f14dd6eeaa7498865cb12744a2b71b58a2de7c995b771b0f4cceadfa3984d2a9', -18.8, -3.0],
    ['order', 'Vad får det lov att vara?', 12908, 'a875068ad3f1e1f0e5ab87909cd1b9b12f4b0d3f96836bd55ac9d1fa0d6aba36', -18.9, -3.0],
    ['tonight', 'God kväll! Vad blir det i kväll?', 20396, '141724881ce77b9949b2326b6d2d02312448ac0653823d306bbdc2d23d5afd3f', -19.0, -2.1],
    ['more', 'Var det något annat?', 11948, '29d76e0deccfac2c45365f0f26d0b7df02cb033d1bb2fbbf71339ed6f8b356f4', -20.1, -2.9],
    ['seat', 'Slå dig ner. Vad blir det?', 18476, '37cba43d6feb93f2b67bd23a4bb7d7bc5c91195fdc6c76236485cf1922a9f18e', -19.0, -4.0],
    ['wait', 'Ingen brådska. Jag finns här när du har bestämt dig.', 31148, 'b03c957b21d5e17c34d34b8965f56f99e8b312dccc01e9002af964a757bcd063', -18.4, -3.0],
    ['service', 'Ja, till din tjänst.', 14252, '85eed11f6e6820f155eec60532a1bae42ae76189b28e40a7dc6ece4cdf666bd4', -19.0, -4.0],
    ['arrive', 'Här är jag. Vad får det lov att vara?', 19244, 'ad73431b0c34313820e125ae95481057fd24cc82547fdee758691898f9694b51', -18.9, -3.1],
    ['offer', 'Vill du prova den här?', 13100, '5abc8df1a6a8d7c751e4a4405e046e368c84de2de67c933cae41a2524212f691', -19.0, -4.3],
    ['choose', 'Vad får det lov att vara?', 12908, '09f617ac4bf37b35cdba566e3b795154cd3c9f141512ef05deb00bb0a9edc102', -19.3, -2.9],
    ['choice', 'Ett utmärkt val.', 14444, 'fdc20b82482c4c9b94ed698fee068c36e9e155a0b1d59a4fa499e231aeb11a76', -19.6, -1.7]
  ])
]

/** Stable IDs, independent of catalogue order and of who plays a role in the host. */
export function voiceTake(speaker, line) {
  const take = voices.find(voice => voice.id === speaker)?.takes.find(take => take.id === line)
  if (!take) throw new RangeError('Unknown voice or line')
  return take
}
