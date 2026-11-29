# CIS341 Project 2: A photo gallery we can search and organise

Build a searchable photo gallery in Gradio. Work in a group of up to three. The project is worth 100 marks. See Appendix A for the detailed rubric.

**Tentative specification.** We may make minor changes to the description. **The grading scheme is fixed.** Check the Project 2 submission page on Moodle for updates.

| Part | What it covers | Marks |
| --- | --- | --- |
| Baseline | Text search over the 50 supplied photos, with an interface and tests | 30 |
| Extras | Your choice of additional features, up to 50 marks | 50 |
| Presentation | Group demonstration (8) and individual explanation and questions (12) | 20 |

## 1. Motivation

In Assignment 2, we gave CLIP one dog photo and asked which breed name fit it best. In this project, we give it one description, such as “a dog on a beach”, and ask which photos fit those words best. The same image-to-text similarity lets us classify one photo against many labels or search many photos with one description.

If you add video search, think of each clip as a contact sheet made from a few frames. CLIP can compare the query with each frame just as it compares the query with a photo. A match takes us back to the right moment in the clip.

## 2. Working in a group

We recommend groups of two or three. Working alone is discouraged unless you are a part-time student. The same requirements apply to every group size. See Deadlines and submission checks for group registration.

Put a contribution table at the top of your notebook. For each member, give the full name, the student ID, the parts they built and the parts they tested. Each member should be ready to show their contribution and answer questions about it during the presentation.

Group members normally share the marks for the baseline, extras and group demonstration. Each member earns their own marks for explaining their work and answering questions. If the contribution table and the presentation show that a member contributed little to the project, we may adjust that member's marks.

## 3. The gallery we start from

Download `sample.zip` from Project 2 Submission Box on Moodle. It contains the 50 photos every group uses for the baseline. Use English for text and voice queries in this project.

## 4. Baseline (30%)

Build and test text search over the 50 supplied photos before you extend the gallery.

<!-- page 2 of 13 -->

### Step 1: Environment and gallery (2.5%)

In your notebook, install the libraries and set the folder that contains the unpacked photos. Print the photo count and display a few to check that you loaded the right files. Use a GPU when the notebook detects one and support CPU execution.

Give each photo a unique ID that stays the same when you add photos or reload the gallery. You can use the filename if it is unique. Use this ID to look up the photo and any tags or rating you save for it.

### Step 2: Pre-computing the embeddings (7.5%)

An index is the set of saved photo vectors and the information we need to find their files. Use one CLIP model for both photos and text. ViT-B/32 from the CLIP lab is one option. Correct each photo's orientation using its camera metadata if present, convert it to RGB and apply the model's preprocessing. Normalise each vector to length 1. The dot product of two unit vectors gives their cosine similarity.

Print the shape of the embedding matrix. There is one row per photo and one column per embedding dimension. Store each row with its photo ID and path so a high score leads to the right image, even after reloading the index.

Save the matrix, IDs and paths together somewhere that survives a Colab restart, such as Google Drive. Reload them in a later cell. Run the same query before and after reloading and show that the photo IDs come back in the same order. Keep the code to rebuild the index from the shared gallery so we can run your notebook in a fresh Colab session.

![Each photo gets a saved CLIP vector. A search encodes the text once and compares it with those vectors.](images/clip-index-flow.png)

*Each photo gets a saved CLIP vector. A search encodes the text once and compares it with those vectors. Photo credits for the figures are in Appendix B.*

### Step 3: Searching (10%)

Write `search(query, k=5)`, where `query` is an English description and `k` is the maximum number of results. Encode and normalise the text with the same CLIP model you used for the photos. Score it against the saved photo vectors by cosine similarity. Return a list of `(path, score)` pairs from highest to lowest score. When `k` exceeds the gallery size, return all available photos. For a blank query, return no results and give the caller a clear way to report the problem. Run two queries directly in the notebook and show the returned photos and scores.

We will call `search` directly in a fresh Colab session using our own queries against the 50 supplied photos. If your app uses an extended gallery, show how to select the supplied 50 for this test. The search function must work before launching Gradio.

### Step 4: The base interface (5%)

Build the Text Search interface with a text box, a Search button and a `gr.Gallery`. Pressing Search calls `search(query, k=5)` and shows the five photos in rank order. Display each photo's ID and similarity score as a number. Let the user select a thumbnail to see a larger view and its caption.

Replace the photos and captions on every new search. A blank query should clear the results and ask the user to enter a description. Try both actions. The four screenshots in Step 5 also serve as evidence for Step 4. If Colab's view is too narrow, open the Gradio link in a browser tab for the screenshots.

![Example text search layout with a query, Search button and five results.](images/text-search-layout.png)

*Example text search layout with a query, Search button and five results. Filenames identify the photos. The scores are illustrative.*

The figure is one layout you can use. Keep the query, the result order and the captions visible in whatever layout you choose.

### Step 5: Testing the search (5%)

Look through the 50 supplied photos first. Prepare at least eight queries, including four with one clear match, two with several possible matches and two for subjects absent from the gallery. Before running each query, write the IDs you would accept. For a missing subject, record “no match expected”.

Put each query, its expected matches, the five returned IDs in order, and the number of acceptable results in one table. You can reuse two of these queries for the direct calls in Step 3. Paste interface screenshots for four of the queries, including one missing-subject query. For one of the screenshots, compare the IDs and order with the result of calling `search` directly.

Explain each unexpected result. For example, check whether the expected photo is in the gallery, whether search ranked it too low, or whether Gradio displayed a different image. For the missing-subject queries, describe what the app showed. A ranking can return its nearest photos even when none are relevant.

## 5. Extras (50%)

The listed extras are worth 57.5 marks in total. Choose the ones you want to build. You can earn up to 50 marks in this section. For each extra you claim, show the feature working on real inputs in notebook outputs, screenshots or the presentation demo.

If you have another idea for the gallery, ask your lecturer before you start so we can agree on its scope and marks.

### Extra data (2.5%)

Add a varied collection of photos, with different subjects and scenes for people to search. A gallery about Hong Kong, for example, could include streets, markets, parks and public transport. A large pack of similar photos, such as an Assignment 1 weather dataset added in bulk, does not count. Use photos your group took or sources such as Pexels and Wikimedia Commons. If you plan to rate quality, include some photos with visible problems so you can test your scale.

Record where the new photos came from and share the full gallery using Google Drive or OneDrive. Encode the added photos with the same CLIP model as the supplied photos. Show two searches whose results include added photos.

Earn 0.01 marks per qualifying added photo, up to 250 photos from your varied collection. Each counted photo must be distinct, usable, shared and searchable. For example, 50 qualifying photos earn 0.5 marks and 250 earn 2.5 marks. Leave out videos and any deliberate copies used to test duplicate detection.

To earn marks for any other extra, use at least 50 qualifying added photos, alongside the 50 we supplied. Use the same counting rules for this minimum.

### Tabs for the extra features

Keep Text Search on the first tab. Add tabs for the extra features users interact with, such as Search by Photo, Browse by Tag or Add Photos. Put video retrieval in Text Search so a user can see photos and video moments in the same results list.

![The full Text Search tab shows ranked photos and video moments, and a preview of the selected clip.](images/text-search-mixed-media.png)

*The full Text Search tab shows ranked photos and video moments, and a preview of the selected clip. This example also shows saved photo tags and ratings. A still photo stands in for the video frame.*

Related actions can share a tab. For example, Browse by Tag can also show ratings. You can calculate tags and ratings in the notebook and load them in the app. Share index updates across tabs so text search can find a photo added through Add Photos.

### Using a decision model

For tagging and rating, use **Perplexity Decider V1.2** through OpenRouter, with model ID `perplexity/pplx-decider-v1.2`. Each request contains one photo and the questions you want to ask about it. Use a yes/no question (`noul`) for each tag because several tags can apply. For quality, use one multiple-choice question (`choice`) to pick a single rating. The API guide shows how to send the photo and questions.

> Decider V1.2, OpenRouter's guide to multimodal decisions

These extras are worth 15 marks altogether. Tagging and quality are worth 5 each, and the listings that use their results are worth another 5. Show the tags or rating you computed on ordinary photo results and in the photo preview. If you built both, show both. The listings extra adds browsing, filters and search within those filters.

<!-- page 5 of 13 -->

Try your questions on one photo first and check whether the answers make sense. Correct its orientation as you did for CLIP. If you resize the input, keep the details needed to answer your questions. You can ask about tags and quality in the same request. Save the original answers under the photo ID, then save the tags or rating your rules produce. When you rerun the notebook with the final questions, reuse any answers already saved for those questions.

Find the OpenRouter course key directly in the Project 2 Submission Box description on Moodle. Select the text in the outlined box to reveal the key, then store it in Colab's Secrets panel. The key has a shared usage limit. Save and reuse Decider's answers. Show Decider's outputs and your checks in the notebook. You may also share the saved files for marking.

### Tagging with a decision model (5%)

A tag is a short label we attach to a photo, such as Dog, Indoors or Food. If someone wants to browse every photo with a dog in it, they can select Dog from a list and see the photos with that tag. They can return to the same set without typing a new search. A dog under a café table can have both Dog and Indoors. A photo can also have no tags.

Your group defines about 10 tags for its gallery. For each tag, write its name, a yes/no question that decides when it applies, and an example near that boundary. Fix the list and definitions before tagging the full gallery. If you change a definition later, you may have to pay to check that tag again for every photo. Use the same tag list for every photo in the submitted project. In the app, users can choose from your tags if you build Listings from saved results. Letting users create or edit tags is a possible future feature.

| Tag | Question we could ask | Where we would draw the line |
| --- | --- | --- |
| Dog | Is a real dog recognisable anywhere in the photo? | Count a partly hidden dog if you can recognise it. Exclude a dog printed on a T-shirt. |
| Food | Is actual food or a drink visible? | A cup with visible coffee counts. A closed takeaway box gives too little evidence. |
| Indoors | Is the main scene inside a building? | A café interior counts even if we can see the street through a window. An open-air terrace goes under Outdoors if you define that tag. |

Run your questions on the extended gallery. Decider gives a value from 0 to 1 for how likely each answer is “yes”. Explain how you turn those values into tags. For example, attach Dog at 0.70 or higher, leave it off at 0.30 or lower, and mark values in between as uncertain. A failed request is unprocessed. A checked photo with no matching tags has an empty tag list. Save the answers and assigned tags by photo ID. Show one photo with several tags and one that has been checked and has no tags. Display saved tags alongside each photo in regular search results and in its preview.

Use the 50 supplied photos to check the tagging. Apply your tag definitions to those photos yourselves before looking at Decider's answers. Compare your labels with Decider's tags for the same photos in a table. Show a few disagreements and explain what you see in each photo. For example, did the model miss a partly hidden dog, or did your definition leave that case open?

### Rating quality with a decision model (5%)

Suppose your gallery returns several photos of a dog on a beach. A viewer who wants to see the dog's face clearly can filter by quality. Ask Decider one question about each photo. How clearly can you see the main subject? Give it these three options:

| Rating | What to look for |
| --- | --- |
| 3. Clear | The subject is sharp and well lit enough to see its details. |
| 2. Some detail lost | The subject is easy to recognise, but blur or dim light hides some details. |
| 1. Hard to make out | Blur or darkness makes the main subject hard to recognise. |

<!-- page 6 of 13 -->

Use a single choice question with the level descriptions as its options. Decider returns a probability for each option and identifies the most likely one. Use that option as the photo's rating. For example, a dog with a slightly blurred but recognisable face could receive 2. You can adapt the three descriptions to suit your gallery. Apply the same options to every photo and show Unrated if there is no usable answer.

Save the ratings and the model answers by photo ID for the extended gallery. Display the rating alongside each photo in regular search results and in its preview. Show photos from the highest and lowest ratings you obtained. Discuss examples where you would give a different rating. For instance, did the model mark a photo down for a blurred background when the subject was sharp?

### Listings from saved results (5%)

Build a browse tab that uses the tags or quality ratings you already saved. Selecting Cat, for example, shows photos with that tag even if the user leaves the search box blank. They can also sort or filter by quality if you built ratings. For a user looking for a clear photo of a cat in the snow, first apply their filters, such as Cat and 3 (clear), then rank the eligible photos for “in the snow”. Show a message if the filters leave no photos.

Read the saved tags and ratings when a user browses or searches. Show the tags or rating beside the photo. If you implemented tagging only, you can earn the marks for tag filtering and search within a tag. If you implemented rating only, you can earn the marks for quality controls and search within a quality filter. See Appendix A for the split.

![With the optional search box blank, the browse tab shows photos tagged Cat that meet the minimum quality setting.](images/browse-by-tag.png)

*With the optional search box blank, the browse tab shows photos tagged Cat that meet the minimum quality setting. The tags and ratings are illustrative.*

### Uploading photos (10%)

Use Add Photos to put new files into the gallery so people can find them later. Save each photo with a unique ID and encode it with the same CLIP model as the gallery. Confirm when the new photos are searchable, and ask the user to choose a file if they submit an empty upload. Show that a new photo appears in text search immediately and is still there after reloading the saved gallery. If you also built tagging or ratings, you can show the new photo as pending while those answers are unavailable.

<!-- page 7 of 13 -->

Each tier builds on the previous one:

| Upload tier | What the user can do | Maximum marks |
| --- | --- | --- |
| One photo at a time | Add photos one after another. Earlier uploads stay in the gallery. | 4 |
| Several photos at once | Select several photo files and add them together. Encode only the new photos and append their vectors to the saved index. | 7 |
| A ZIP archive | Upload one ZIP containing photos. Extract its photos and add them through the same batch process so they can be searched. | 10 |

### Searching by photo (5%)

Suppose someone has a photo of a sailboat and wants to find similar photos in your collection. On Search by Photo, let them choose the query image, preview it and press Search. Use the same CLIP image encoder and preprocessing as for the gallery photos. Normalise the query vector and show the closest photos already in the gallery, with their IDs and similarity scores. Treat the query image as temporary.

Try one photo from outside the gallery and one that is already in it. For the second case, show whether your app identifies the original photo in the results or leaves it out so the user can see similar photos first. Explain one similarity you notice. A photo of a dog in the snow might bring back another animal with the same background.

### Voice search (5%)

Voice search lets someone say a description they would otherwise type, such as “a cat on a chair”. On a voice-search tab, let them record a short English query. Pressing Search transcribes it with Whisper or another speech-to-text model and passes the transcript to the same text search used by the baseline. Show the transcript and results together so the user can check what the app heard. If there are no usable words, ask them to record again. The transcription lab will be available before the first submission deadline.

Show a voice query from recording to results. Also show a misheard query or a poor match. If the transcript differs from what you said, try the intended words in Text Search to see whether fixing the transcript improves the results.

### Searching photos and videos together (10%)

Suppose someone wants to find a sailboat near the shore, including a moment they remember from a longer clip. Search the photos and representative video frames together. This task matches what is visible in those frames. When a frame matches, its timestamp tells the viewer where to look in the original clip.

1. **Choose the frames.** Add several short clips and explain how you choose the frames that represent them. With evenly spaced sampling, choose a maximum of N frames per video and place them at equal intervals across its duration. For example, with N = 5 you could sample a 20-second clip at 2, 6, 10, 14 and 18 seconds. For the scene-based approach, use PySceneDetect to find scene changes and pick a representative frame from each detected scene. Show which scenes and frames you used. Keep the actual timestamp of each selected frame.
2. **Save the frame vectors.** Encode the selected frames with the same CLIP image encoder and preprocessing as the photos. Store the normalised vector, a thumbnail or frame reference, the source video and the timestamp for each selected frame.
3. **Show one ranking in Text Search.** Use the same query and cosine similarity to score photos and frames. Return them in one list, best match first. If one clip contributes several similar results, you can keep its highest-ranked frame. A photo result opens the image. A video result shows the matched thumbnail, clip name and timestamp, and opens the clip when selected. The user should be able to find the moment from the displayed time. Automatic seeking is optional.

<!-- page 8 of 13 -->

4. **Test the search.** Show a query that returns both photos and a video result. Check a match from after the opening shot against the frame at its timestamp. Show a weak or missed match and check whether your sampling skipped the scene or CLIP gave its frames a low rank.

| Video search shown | Maximum marks |
| --- | --- |
| Video-only search with either sampling method | 5 |
| Photos and video moments ranked together, using at most N evenly spaced frames per clip | 6 |
| Photos and video moments ranked together, using representative frames from scenes detected by PySceneDetect | 10 |

In the Text Search example above, the selected result is `harbour.mp4`. Its matched frame appears in the list, and the preview opens the clip at 00:18.

### Smart albums (5%)

Smart albums help someone explore an unfamiliar gallery. Use your saved photo embeddings to group similar photos, as in Assignment 2. On the Albums tab, show a representative thumbnail for each group and start with names such as Album 1, Album 2, Album 3 and Album 4.

Selecting an album opens its photos. Let the user rename the album after looking through it. For example, they can change Album 2 to Harbour photos after seeing boats and docks. Show the new name in the album list with the same photos inside. The photos are grouped by their embeddings. Users supply the names.

### Finding duplicates (5%)

When someone has several shots of the same scene, Duplicates helps them decide which ones to keep. Use the saved embeddings to flag possible duplicates above your similarity threshold. Show each pair once, side by side, with both IDs and the score. Suggest which file to keep and give a reason, such as sharper detail or a higher saved quality rating. Leave the files in the gallery for the user to review.

Test one near-identical pair and one pair of different photos that look alike. Say which pairs the threshold flagged and whether those decisions make sense. If you add a near-identical pair just for the test, identify it in your evidence.

## 6. Presentation (20%)

Each group has 7 minutes to present, followed by 3 minutes of Q&A. Attend your group's slot. We will announce the order, individual slots and room on Moodle.

We strongly recommend a live demo. If your group cannot rely on the environment during the presentation, you may play a prerecorded demo during your slot. Be ready to answer questions and show your results in Q&A. If we need clearer evidence, we may ask you to send it afterwards. You only need to present again if there was a critical error in your original presentation and we ask you to redo it.

For the group part (8 marks), show the baseline and the extras you claim working on real inputs. Walk us through one failed search and explain what you checked. We mark how completely you demonstrate the system, the evidence you show and how clearly you present it. A short PowerPoint can help explain the project and its results. Use the demo on its own if it already makes those points clear.

For the individual part (12 marks), show which work you did for the group. Explain why you built it, what result you expected and what you observed. In Q&A, be ready to show that your code runs and explain whether the output supports your claim. An absent member receives zero on the individual part unless the absence is approved under the course's usual rules.

<!-- page 9 of 13 -->

## Grading scheme

| Work | Marks |
| --- | --- |
| Step 1: Environment and gallery | 2.5 |
| Step 2: Pre-computing the embeddings | 7.5 |
| Step 3: Searching | 10 |
| Step 4: The base interface | 5 |
| Step 5: Testing the search | 5 |
| Extras, capped at 50 | 50 |
| Presentation: group demo and presentation skills | 8 |
| Presentation: explaining your work and expected results (individual) | 6 |
| Presentation: demonstrating and explaining results in Q&A (individual) | 6 |
| **Total** | **100** |

Appendix A shows how the marks for each part are awarded.

## What to submit

Choose one representative to submit for the whole group through Project 2 Submission Box on Moodle. Submit only one copy per group for each version.

Include every feature you want marked in your first submission. Submit a working baseline and get your chosen extras ready to demonstrate at the presentation. Features added after the first deadline do not count towards your grade.

1. **One `.ipynb` notebook.** Run it and save the outputs. Put the contribution table and any shared links at the top. Place explanations beside the relevant results and screenshots beside the interface code.
2. **Extra data, if you used any.** Share your added photos and clips, and a record of their sources, through Google Drive or OneDrive. Check that the lecturer can open the link and keep it accessible until marking is complete. The supplied gallery is already available on Moodle.
3. **Saved Decider files, if you choose to share them.** You can provide the original answers, the tags or ratings you saved, and your group's manual tagging labels. Show the results and comparisons you claim in the notebook.

Write your explanations in the notebook. Cite any third-party code or reference beside the cell that uses it. Demonstrate saving and reloading the index. The embedding files are optional if the notebook can rebuild the index from the supplied and shared photos.

## Revising your submission

You will have about a week to improve your first version. The exact revision deadline will be in your first-round feedback. Use this time to fix errors, bugs or other issues in the features you submitted by the first deadline. Submit your updated notebook with a short list of fixes at the top and include any evidence requested in your feedback.

<!-- page 10 of 13 -->

## AI disclosure

Include an AI disclosure beside the baseline work and each extra you attempt. For each part, say who used which tool, what they asked it to do, what it produced, and what your group decided, changed or tested. If a tool wrote a whole part, name it and explain what you checked yourself. If you used no AI assistance on a part, say so there.

**Missing or inadequate disclosure can cost up to 25 marks out of 100.** Give enough detail for us to tell what you did. For example, if you used AI to debug the image index, say which bug you asked it to find and how you checked the fix. Unsupported or false claims about your tests or results can cost further marks under Appendix A.

## Deadlines and submission checks

| Milestone | Date (Hong Kong time, UTC+8) |
| --- | --- |
| Group registration | Group Allocation Form for Project 2 |
| First version due | Sunday, 13 December 2026, 23:59 |
| Presentation | Monday, 14 December 2026, B802 (CBCC). Check Moodle for your group's slot. |
| Final version | Exact deadline in your feedback on the first submission |

Submit the first version by the first deadline. We use it to prepare for your presentation. We grade your final version together with the presentation. Late submissions lose 20% per day, for up to five days.

Click **Submit assignment** on Moodle and check that the status reads **Submitted for grading**. If the status still says Draft, finish the submission. After each deadline, we check that the files and links open and that the notebook outputs show the results you report. Check your grading feedback for any further instructions.

## Academic integrity

Each group must submit its own work. Plagiarism and code sharing between groups are violations that result in a grade of zero and further disciplinary action.

<!-- page 11 of 13 -->

## Appendix A: marking rubric

### A.1 Baseline (30 marks)

| Step | What earns the marks | Marks |
| --- | --- | --- |
| 1 | GPU detected and used when available, gallery unpacked into a stated folder, photo count printed and a few photos shown | 1.5 |
| 1 | A stable ID for every photo | 1 |
| 2 | Every photo opened in RGB with its orientation applied, preprocessed and encoded with one CLIP model, and normalised | 3.5 |
| 2 | Matrix shape shown, with IDs and paths kept in row order | 2 |
| 2 | Index saved and reloaded, with a shown check that the reloaded index gives the same results | 2 |
| 3 | Request encoded with the same CLIP model and normalised, compared by cosine similarity | 3 |
| 3 | `search` returns `(path, score)` pairs, best first, handles an empty request and a large `k`, and is shown on two requests with photos | 3 |
| 3 | We run our own queries in a fresh Colab session against the 50 supplied photos and assess the returned matches | 4 |
| 4 | Text box, button and `gr.Gallery` calling `search`. Results update in rank order, with readable ID and score captions and a larger view. An empty query clears the results and prompts the user. | 3 |
| 4 | Readable screenshots of four requests, including one whose subject is missing | 2 |
| 5 | At least eight requests of the three kinds, with expected photos written before searching and a results table | 2.5 |
| 5 | The interface shown to agree with a direct call to `search` for one request | 1 |
| 5 | Unexpected results explained, including what the app displays for queries with no expected match | 1.5 |

### A.2 Extras (capped at 50 marks)

The data extra is marked per qualifying added photo. To receive marks for any other extra, add at least 50 photos that meet the Extra data criteria. Use Gradio tabs as shown in Section 5, with mixed photo and video results in Text Search.

For video search, apply the maximum for the method and interface shown. A video-only search is capped at 5 marks. A mixed photo and video search is capped at 6 with evenly spaced frames and 10 with PySceneDetect.

| Extra | What earns the marks | Marks |
| --- | --- | --- |
| Extra data | 0.01 marks per distinct, usable photo from a varied collection added beyond the supplied 50, up to 250 added photos. Share the photos and their sources, index them and show two searches that find added photos. | 2.5 |

<!-- page 12 of 13 -->

| Extra | What earns the marks | Marks |
| --- | --- | --- |
| Tagging | About 10 fixed tags with definitions, boundary examples and a rule for interpreting Decider's answers | 1.5 |
| Tagging | Answers and tags saved by photo ID and reused. Regular photo results and previews show the saved tags. The work shows a photo with several tags and one with none. | 1.5 |
| Tagging | Your own labels for the 50 supplied photos compared with Decider's tags for those photos, with disagreements examined | 2 |
| Quality | One Decider `choice` question with clearly defined rating options and a rule for saving the selected rating or marking a photo Unrated | 1.5 |
| Quality | Answers and ratings saved by photo ID. Ordinary photo results and previews show the rating or the Unrated state. | 1.5 |
| Quality | Highest- and lowest-rated photos shown, with surprising ratings discussed | 2 |
| Listings | Filtering by saved tags in the interface | 2 |
| Listings | Sorting or filtering by saved quality ratings in the interface | 1 |
| Listings | Text search ranks the photos that pass a tag or quality filter, using saved answers. Either filter can earn these marks. | 2 |
| Uploading | Single photos added one at a time with clear feedback, unique IDs and working search before and after reload | 4 |
| Uploading | Several files added in one action. Only the new photos are encoded and added to the index. | 3 |
| Uploading | Photos imported from one ZIP archive through the same batch process and found in search | 3 |
| Searching by photo | A query photo encoded with the same model as the gallery, returning ranked photos with IDs and scores | 3 |
| Searching by photo | A stated and shown decision for a query photo already in the gallery | 2 |
| Voice | One click from a recording to the results | 2 |
| Voice | The transcript shown to the user | 1 |
| Voice | A misheard or poor request shown, with its cause explained | 2 |
| Videos | Representative frames from different times encoded with CLIP. The sampling choice is explained and the video name, matched frame and time are saved with the vector. | 3 |
| Videos | Text-to-frame search shows a verified match after the opening shot, a way to play the source clip, and an explanation of a weak or missed match. | 2 |
| Videos | One Text Search query scores photos and representative frames with the same method and puts them in one ranked list. A mixed-media example shows this working. | 3 |
| Videos | Users can open a photo or play a video from the shared results. The video result shows the matched frame and time. | 2 |
| Albums | Clusters from photo embeddings are shown as browsable albums with representative thumbnails and the correct members | 3 |
| Albums | Albums start with numbered names. A user can rename an album and see the new name on the same group of photos. | 2 |
| Duplicates | Near-identical pairs found with the image embeddings and an explained threshold, shown side by side | 3 |
| Duplicates | A suggestion of which photo to keep, with a reason | 2 |

<!-- page 13 of 13 -->

### A.3 Presentation (20 marks)

| Item | What earns the marks | Marks |
| --- | --- | --- |
| Group | Execution and completeness. Demonstrate the baseline and claimed extras on real inputs and show the resulting output. | 5 |
| Group | Clear, organised delivery. Guide the audience through the demo and explain what your evidence, including one failed search, shows. | 3 |
| Individual | Identify your own contribution, why you made it and what result you expected. | 6 |
| Individual | In Q&A, show or explain how your code runs and use the output to support or correct your claims. | 6 |

### A.4 Evidence and AI disclosure

- To earn credit for a feature, show what it produces on a real input. Code alone or a screenshot of the app opening is insufficient.
- We award credit for actual model results. Hand-written answers or rules that replace the required model's output receive no credit for those results. You may use rules to turn genuine model answers into tags or ratings as described in Section 5.
- We judge claims against the output you show. An honest explanation of a weak result can earn the marks for testing and analysis.
- We use the notebook outputs, the demo and any additional evidence you share to mark extras. If data or a link is missing, we can only award marks for work we can verify.
- Members who cannot explain work they claim may lose individual presentation marks for it.
- Missing, vague or misleading AI disclosure can cost up to 25 marks out of 100. False claims about checks or results can cost further marks.
- Each feature is marked against its own rubric. A fault already reflected there carries no separate flat penalty.

## Appendix B. Photo credits for the mockups

The Wikimedia Commons photos were cropped for the figures. The filenames shown in the mockups are examples.

| In the mockup | Photograph and credit |
| --- | --- |
| `cat-by-door.jpg` | Calico cat in Assisi, Terragio67, CC BY-SA 4.0 |
| `cat-in-snow.jpg` | Cat on snow, Von.grzanka, CC BY-SA 3.0 |
| `tabby-on-ledge.jpg` | Cat November 2010, Alvesgaspar, CC BY-SA 3.0 |
| `tabby-closeup.jpg` | Domestic cat face shot, Augustus Binu, CC BY-SA 3.0 |
| `cat-on-chair.jpg` | Domestic cat 2011, George Chernilevsky, public domain |
| `sailboat-at-dusk.jpg` | Vents du Sud, Christian Ferrer, CC BY 4.0 |
| `harbour.mp4` preview | Moored sailboats, nick hoke, CC BY 3.0 |
| `rocky-shore.jpg` | Evening on Kathleen Lake, Jakub Fryš, CC BY-SA 4.0 |