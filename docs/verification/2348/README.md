# Liggpose i L1007 på Windows

Windows 11, Unreal Engine 5.8.4 (58902052), D3D12 och RTX 3080. Testet kördes den 4 december 2026 kl. 12.32–12.33 UTC på den ordinarie spelarkartan med separat syntetisk profil. Editorfönstret renderades dolt och ljudet var av. Provkoden var i `81710d559093e52d4129191c25529bb48a3acd30`, med fem byggda avatarpaket från `0385c9f1`. Editor och automation avslutade med kod 0. Automation registrerade fem varningar om `Invalid Lod 0` på samma kläddel och en HTTP-timeout från editorns bakgrundsprob.

Ordinarie E nådde liggplatsen i dubbelsängen. Kroppen i förstaperson, spegelfiguren och en syntetisk peer bar alla `495374113` och fick samma faktiska skelettpunkter. Höften hamnade vid sängens kroppshöjd. Huvudet hamnade 4,60 cm från kuddens markerade horisontella position och fötterna 83,09 cm längs sängen från höften. Hallens spegelkamera hade rätt reflekterat läge för den verkliga spelkameran. Andra E återställde gångkapseln, dolde förstapersonskroppen och satte spegelfiguren i stående pose. Därefter provades sängens befintliga sittplats med riktigt E. Det vänstra knät pekade 42,3 cm framåt från höften och foten var 43,2 cm lägre. Ett sista E lämnade även sittplatsen. [Mätvärden](result.json).

| Förstaperson | Spegelfigur | Fjärrfigur |
| --- | --- | --- |
| ![Vyn från sängen visar den egna kroppen](first-person.png) | ![Spegelfiguren ligger vid rätt kudde](mirror-body.png) | ![Fjärrfiguren ligger vid samma kudde](peer-body.png) |

Bilderna är 960 × 600 pixlar. Förstapersonsbilden är från den vanliga spelkameran. De två yttre bilderna togs med samma extra scenkamera vid sängen för att se figuren som hallens spegel annars renderar och den separata kropp som den ordinarie peer-mottagaren skapade. För peer-bilden doldes spegelfiguren i provet. Peern kom från en syntetisk lokal närvaroram. PNG-filerna har olika SHA-256 och samma mask över den orange tröjans 13 033 pixlar i de två yttre bilderna. [Bildmätningar](image-checks.json).

Webbens `applyRestPose` med pose 2 gav ett ensekundsklipp med 16 spår på 15 ben. Två exporter gav samma SHA-256 `fa0046b300469c4c9b49a629833ac10efeb04226e4bd387e10bfc54b1c8a8757`. Avkodade positioner och rotationer matchade den ordinarie webbposen inom 0,000001. Stockbyggarnas `--check` accepterade 17 riggpaket och 107 utseendepaket. Lokala källprov kontrollerade 710 träffzoner, 4 000 slumpmässiga utseenden tillsammans med 16 fasta exempel och 318 närvaroankare. [Webbens benmätningar](web-pose.json) · [SHA-256 för byggda och provade paket](authored-packages.sha256).

Övriga poser, den rörliga förstapersonskroppen, trappor, ansikte och blick, väder och sociala handlingar följs i [#2348](https://github.com/solwation/lunden-3d-apartment/issues/2348). En full session över levande webbtransport återstår.
