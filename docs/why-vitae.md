# Why build your CV this way?

You can write a CV in Word, design one in Canva or fill in a template site. Plenty of people get interviews that way. So why would you build it as a small program instead? This page gives the plain answer, including the cases where Word is perfectly fine.

## What usually goes wrong with a typical CV

Here is the same CV twice. On the left, a typical Word-style layout with a blue sidebar. On the right, the same facts built with vitae.

![Before and after: the same CV as a typical Word-style layout and as built with vitae](assets/listing/00-before-after.webp)

Look at the left one. It looks fine to a person. Software sees something else:

- **The sidebar can be read second.** Hiring software reads text in the order it is stored in the file, not the order your eyes follow. In this example, the sidebar holding the contact details comes out after the first sections, so the phone and email end up in the middle of the experience.
- **A link breaks at the end of a line.** The LinkedIn address is too long for the narrow column, so it wraps. The software reads it without its hyphen ("exampleobrennan"), and the link no longer matches the profile.
- **The bottom of the page is empty (about a fifth).** Nothing is wrong with the content, but the page looks unfinished, and nobody decided it should be that way. It is just what was left over.
- **Skill bars say nothing to software.** A bar that is "80% full" is a drawing. A recruiter cannot tell what 80% means, and a program sees no text at all. Plain words ("Python, SQL, advanced") carry the information.

Other problems that can happen, not shown in that picture:

- A page that overflows by three lines onto a second page.
- A section that starts at the bottom of page 1 and finishes on page 2.
- Hidden or tiny text, added by a template to stuff in keywords. If someone finds it, it looks like cheating.
- The same popular template as thousands of other candidates.

None of these are your fault. Word and Canva let you place things anywhere, and they never tell you when a page has gone wrong.

## Why a CV written as code helps

The idea is simple. Your CV is written as plain text in a file, and a program turns that file into the PDF. The program here is [Typst](https://typst.app). It plays the same role as LaTeX, which academics have used for decades.

You do not need to learn either one. The AI agent writes the file for you, and you keep the editable source.

What you get from that:

- **Content and look are separate.** Your facts live in one place. Change the design and nothing needs retyping.
- **One set of facts, many CVs.** The same facts give a 1-page version, a 2-page version, and a version tailored to each job posting.
- **Page breaks you can count on.** The layout is computed, not nudged by hand. The page count is exact, and the same file gives the same layout every time.
- **Clean text under the design.** The text in the PDF comes out in reading order, so software reads your name, then your contact details, then your experience.
- **You can track changes.** It is a text file, so you can see exactly what changed between two versions of your CV, and go back to an older one.
- **Free, open source, and on your computer.** The tools do not need an account, and your CV is not uploaded to a design site. (The AI agent you use still sends your text to its model provider, as it does for any task.)

**Typst or LaTeX?** The same idea: you describe the document, the program lays it out. Typst builds a PDF in a fraction of a second, its syntax is easier to read, and its error messages say what is wrong. If you already know LaTeX, nothing stops you from using it. For most people, Typst is the lighter choice.

## What vitae adds

A tool that only turns text into a PDF still lets you make a bad CV. Vitae adds the checking and the judgment:

- **Every build is checked on the finished PDF.** Is the page count right? Is the page properly filled, not half empty? Is any section cut across two pages? Does the text come out in order? Is any text hidden or too small to read? Is the contrast good enough? Is the file accessible?
- **Nothing is invented.** Your facts are the only source. If something is missing, vitae asks you instead of making up a number or a skill.
- **Simulated reviewers.** Several simulated recruiters and hiring managers critique the CV. A comment is kept only if it holds up, and you see what was applied or rejected.
- **Local conventions.** Paper size, photo or no photo, section names and date style change by country. Québec, France, the United States and many more are covered.
- **14 design families**, so your CV does not look like everyone else's.
- **It can start from the CV you already have.** Give it a PDF or a Word file and it can evaluate it, or update it for a new posting without starting over.

The text-reading checks are measured, not guessed. 51 PDFs built with vitae were read back by seven text-extraction engines of the kind hiring software uses. The engines that read text in its normal order lost no contact detail and merged no words. Method and results: [docs/extractors.md](extractors.md).

## When Word is fine

Be honest about this. Vitae is not the only way to a good CV.

- A simple, single-column file is the safest shape for any software, whatever made it. Sidebars, text boxes, tables and skill bars are the usual trouble, not Word itself.
- Some employers ask for a `.docx` file. Vitae can produce a `.docx` or `.odt` copy, derived from the PDF. It needs LibreOffice installed, and the copy is plain by design.
- **What we measured, and what we did not.** We compared PDFs from Typst, Word, Google Docs, Canva and LaTeX. A clean one-column Word or Google Docs file is read about as well as ours. Columns, tables and text boxes are what mix up the text, whatever the tool. We had few Word files with columns and only eight real Canva files, so take those results as a sign, not a rule. Details: [docs/extractors.md](extractors.md).
- A better-built CV does not guarantee an interview. It removes avoidable reasons for being skipped. Your experience and the fit with the posting still decide.

If you already have a clean one-column Word CV that you are happy with, keep it. If you are fighting a template, your pages never come out right, or you need several versions of the same CV, this method will save you time.

## Try it

Install steps are in the [README](../README.md#install). To see what the designs look like, open the [gallery](../GALLERY.md).
