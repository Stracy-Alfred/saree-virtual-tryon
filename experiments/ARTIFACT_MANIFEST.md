# Artifact manifest

Status on 2026-12-07 (Asia/Calcutta): public metadata and source review. **Both candidates remain blocked.** This manifest identifies the intended artifacts and missing bindings. Every payload checksum below is publisher metadata; local file digests require authorised acquisition. The [frozen pipeline specification](PIPELINE_RESOURCE_SPEC.md) governs configuration. See the [licensing ledger](../research/LICENSING_REVIEW.md) for the excluded candidates.

## P1: FASHN VTON v1.5, proposed parser-free build

| Element | Immutable identity and public evidence | Rights and status |
|---|---|---|
| Core code, pose wrapper, transforms, sampler and native unpad/RGB output | `fashn-AI/fashn-vton-1.5` at `7c0f10af3f91ad4048fe9729c470a13ef905d25a`, declared 1.5.0. [Source and dependency declaration](https://github.com/fashn-AI/fashn-vton-1.5/blob/7c0f10af3f91ad4048fe9729c470a13ef905d25a/pyproject.toml), [pipeline](https://github.com/fashn-AI/fashn-vton-1.5/blob/7c0f10af3f91ad4048fe9729c470a13ef905d25a/src/fashn_vton/pipeline.py), [Apache licence](https://github.com/fashn-AI/fashn-vton-1.5/blob/7c0f10af3f91ad4048fe9729c470a13ef905d25a/LICENSE) | Commercial reuse grant subject to terms. Variant source, diff, build hash, import graph and numerical preprocessing equivalence are unresolved. Review any copied pose code against upstream notices. |
| Generator checkpoint | `fashn-ai/fashn-vton-1.5`, proposed pin `7720683168567eb5a2a4c67f15116c6e29c83ded`, `model.safetensors`, 1,943,668,048 bytes, SHA256 `d6cd38286885bc29fa487ea9383f80ffeb95862e7747c630d42c5d3c05bdd35a`. [Author card](https://huggingface.co/fashn-ai/fashn-vton-1.5/blob/7720683168567eb5a2a4c67f15116c6e29c83ded/README.md), [main pointer metadata](https://huggingface.co/fashn-ai/fashn-vton-1.5/raw/main/model.safetensors) | Author Apache-2.0 statement. Exact immutable raw pointer was inaccessible in lead lookup. Require revision-specific digest binding and review upstream training inputs, synthetic triplets/teacher provenance and applicable output terms. |
| Detector | `fashn-ai/DWPose` at `548b5df25b84d9f4aac0611dfa1c2a7a12f15571`, `yolox_l.onnx`, 216,746,733 bytes, SHA256 `7860ae79de6c89a3c1eb72ae9a2756c0ccfbe04b7791bb5880afabd97855a411`. [Pinned pointer text](https://huggingface.co/fashn-ai/DWPose/raw/548b5df25b84d9f4aac0611dfa1c2a7a12f15571/yolox_l.onnx) | Exact pointer confirmed by specialist. Publisher Apache label. Exact source checkpoint/re-export and applicable model/data obligations need evidence. |
| Pose estimator | Same DWPose pin, `dw-ll_ucoco_384.onnx`, 134,399,116 bytes, SHA256 `724f4ff2439ed61afb86fb8a1951ec39c6220682803b4a8bd4f598cd913b1843`. [Pinned pointer text](https://huggingface.co/fashn-ai/DWPose/raw/548b5df25b84d9f4aac0611dfa1c2a7a12f15571/dw-ll_ucoco_384.onnx) | Exact pointer confirmed by specialist. Verify rehosting and conversion lineage, upstream weights grant, annotation and individual training-image terms and notices. [Pinned release tree](https://huggingface.co/fashn-ai/DWPose/tree/548b5df25b84d9f4aac0611dfa1c2a7a12f15571) |
| Excluded parser | FASHN Human Parser `f2771f2fb8655349e87e2869bbde7ace0bd06f2c` and NVIDIA SegFormer `65fa8cfa9b52b6ee7e8897a98705abf8570f9e32`. [Parser licence](https://github.com/fashn-AI/fashn-human-parser/blob/f2771f2fb8655349e87e2869bbde7ace0bd06f2c/LICENSE), [NVIDIA licence §3.3](https://github.com/NVlabs/SegFormer/blob/65fa8cfa9b52b6ee7e8897a98705abf8570f9e32/LICENSE) | Noncommercial research/evaluation restriction on the inherited terms. Stock initialization calls the parser even with segmentation-free flags. Exclude package, imports, construction, prediction, label lookups and implicit downloads. For later P1 approval require static import audit plus synthetic branch/tensor equivalence evidence and reviewed build artifact. |

The variant is limited to the frozen single garment, flat-lay, segmentation-free path and supplies no explicit material, blouse or drape text control. Image decode/orientation and PNG write add Pillow/native codec obligations. A separately proposed protected-region composite is outside EXP-0.1.

Preserve the attributions for the vendored DWPose wrapper from the pinned package. Audit nested origin, licences and notices for the concrete build. [Pinned DWPose initializer](https://raw.githubusercontent.com/fashn-AI/fashn-vton-1.5/7c0f10af3f91ad4048fe9729c470a13ef905d25a/src/fashn_vton/dwpose/__init__.py)

The FASHN snapshot's [immutable tree](https://huggingface.co/fashn-ai/fashn-vton-1.5/tree/7720683168567eb5a2a4c67f15116c6e29c83ded) lists the checkpoint. Its [file history](https://huggingface.co/fashn-ai/fashn-vton-1.5/commits/main/model.safetensors) shows addition at `0a14430cd7336bad63b6cfa45ae25f894759b60d`; the [parent](https://huggingface.co/fashn-ai/fashn-vton-1.5/commit/b0ef701fb7344134c45dda1087e40290805a8cc4) and [tip](https://huggingface.co/fashn-ai/fashn-vton-1.5/commit/7720683168567eb5a2a4c67f15116c6e29c83ded) changed README only. This corroborates the matching mutable pointer at the pinned revision. Obtain an exact authoritative pointer/digest binding for the release record and compare local SHA256 before authorised load.

The [upstream DWPose ONNX branch](https://github.com/IDEA-Research/DWPose/tree/onnx) names both files. The [detector upstream pointer](https://huggingface.co/yzd-v/DWPose/raw/1a7144101628d69ee7a3768d1ee3a094070dc388/yolox_l.onnx) and [estimator upstream metadata](https://huggingface.co/yzd-v/DWPose/blob/main/dw-ll_ucoco_384.onnx) match the rehost's published digests. Upstream describes COCO and UBody training/distillation. [COCO terms](https://cocodataset.org/dataset/termsofuse.htm) distinguish annotation rights and individual image rights. The [official UBody project](https://osx-ubody.github.io/) links a [registration with noncommercial research scope](https://docs.google.com/forms/d/e/1FAIpQLSehgBP7wdn_XznGAM2AiJPiPLTqXXHw5uX9l7qeQ1Dh9HoO_A/viewform). The full linked agreement was inaccessible in review. This is evidence about dataset use, and applicability to the released ONNX, its teacher/distillation and the intended experiment remains unresolved. Obtain scope confirmation, notices and review disposition before considering this path eligible.

## P2: FLUX.2 klein 4B distilled

Source `huggingface/diffusers` at `f982295e2833b737f19b48de06cf1311aafb7462`. The reviewed pipeline encodes an ordered reference list and combines reference tokens. The packaged components provide the transformer, text encoder/tokenizer, scheduler and VAE. S1 has two references and G3 four. The frozen protocol uses four distilled steps and the native PNG output pipeline. [Pinned pipeline source](https://github.com/huggingface/diffusers/blob/f982295e2833b737f19b48de06cf1311aafb7462/src/diffusers/pipelines/flux2/pipeline_flux2_klein.py), [source licence](https://github.com/huggingface/diffusers/blob/f982295e2833b737f19b48de06cf1311aafb7462/LICENSE)

Snapshot `black-forest-labs/FLUX.2-klein-4B` at `e7b7dc27f91deacad38e78976d1f2b499d76a294`. This pinned tree and its actual Apache-2.0 licence text were reopened. Keep the licence and exact model card in the release record. A downstream component or provider agreement can impose separate obligations. Obtain an explicitly scoped decision on applicable BFL terms, packaged encoder/tokenizer/VAE lineage and author training rights evidence. The class names `Qwen3ForCausalLM` and `Qwen2TokenizerFast` do not identify independently cleared upstream checkpoints. [Exact tree](https://huggingface.co/black-forest-labs/FLUX.2-klein-4B/tree/e7b7dc27f91deacad38e78976d1f2b499d76a294), [pinned licence](https://huggingface.co/black-forest-labs/FLUX.2-klein-4B/blob/e7b7dc27f91deacad38e78976d1f2b499d76a294/LICENSE.md)

| Path in snapshot | Bytes | Published SHA256 |
|---|---:|---|
| `transformer/diffusion_pytorch_model.safetensors` | 7,751,109,744 | `9f29f9edcfdae452a653ffb51a534ca4decd389952c225724ff3b94042612a6e` |
| `text_encoder/model-00001-of-00002.safetensors` | 4,967,215,360 | `8c0506e7f4936fa7e26183a4fd8da4e2bdbc5990ba64ae441f965d51228f36ea` |
| `text_encoder/model-00002-of-00002.safetensors` | 3,077,766,632 | `82f2bd839378541b0557bfabaf37c7d3d637071fdcb73302dedd7cf61162ce07` |
| `vae/diffusion_pytorch_model.safetensors` | 168,120,878 | `ca70d2202afe6415bdbcb8793ba8cd99fd159cfe6192381504d6c4d3036e0f04` |
| `tokenizer/tokenizer.json` | 11,422,654 | `aeb13307a71acd8fe81861d94ad54ab689df773318809eed3cbe794b4492dae4` |

Use the exact small-file allowlist in [pipeline resources](PIPELINE_RESOURCE_SPEC.md#public-artifact-manifest-and-rights-status): model index, scheduler config, transformer and VAE configs, text encoder config/generation config/shard index, tokenizer added tokens/template/merges/special tokens/config/vocab and release README/licence. Verify all metadata against the pinned tree and bind actual file hashes before loading. Exclude the duplicate top-level single-file checkpoint, examples, remote code, extra Qwen/base packages, LoRAs, training assets and hosted editing services. Sizes above are the prior verified metadata list, pending per-file lock reconciliation.

## Remaining closure and obligations

The [publisher's self-hosting guidance](https://help.bfl.ai/articles/9272590838-self-serve-dev-license-overview-pricing) distinguishes Apache 4B from paid dev licence offerings. Separately check applicable platform, provider and party-specific agreements. [BFL alternate loader](https://github.com/black-forest-labs/flux2/blob/main/src/flux2/util.py) references the dev-repository autoencoder and the [BFL reference project](https://github.com/black-forest-labs/flux2) describes its autoencoder as Apache-2.0. That loader and its [FP8 encoder implementation](https://github.com/black-forest-labs/flux2/blob/main/src/flux2/text_encoder.py) are lineage clues. Neither binds the actual packaged VAE or bf16 shards. The [pinned Qwen3-4B tokenizer metadata](https://huggingface.co/Qwen/Qwen3-4B/blob/1cfa9a7208912126459214e8b04321603b3df60c/tokenizer.json) matches `tokenizer/tokenizer.json` by publisher SHA256. Retain the applicable [Qwen Apache licence and notices](https://huggingface.co/Qwen/Qwen3-4B/blob/1cfa9a7208912126459214e8b04321603b3df60c/LICENSE); the file match does not bind the two packaged encoder shards or all tokenizer sidecars.

### P2 ancillary metadata

The [publisher API metadata](https://huggingface.co/api/models/black-forest-labs/FLUX.2-klein-4B?blobs=true) reported the exact snapshot SHA above. These Git blob IDs identify small files; the payload checksums above are LFS SHA256 values. The final lock records the file hashes of the authorised copy.

| Path | Bytes | Published Git blob ID |
|---|---:|---|
| `LICENSE.md` | 9584 | `0afa7632c1a195ea6627a3c53e6ebf18d1be3aa5` |
| `README.md` | 9991 | `7b3cca65056e19a6ef27bdd0be671a030f067942` |
| `model_index.json` | 446 | `554a39bf1019138dd0b28809b745df8ef33657c8` |
| `scheduler/scheduler_config.json` | 486 | `7e53605e2643440b310fa554f087641893883c5f` |
| `text_encoder/config.json` | 1536 | `86f951d170cfd1fdc1c8a57a041e05c27b7b789b` |
| `text_encoder/generation_config.json` | 214 | `f5af93d0c7764fa38e3b1cd3aaba1b6307246d3b` |
| `text_encoder/model.safetensors.index.json` | 32855 | `b65d8063815c8679d85bb919337b36fae8de75cf` |
| `tokenizer/added_tokens.json` | 707 | `b54f9135e44c1e81047e8d05cb027af8bc039eed` |
| `tokenizer/chat_template.jinja` | 4168 | `01be9b307daa2d425f7c168c9fb145a286e0afb4` |
| `tokenizer/merges.txt` | 1671853 | `31349551d90c7606f325fe0f11bbb8bd5fa0d7c7` |
| `tokenizer/special_tokens_map.json` | 613 | `ac23c0aaa2434523c494330aeb79c58395378103` |
| `tokenizer/tokenizer_config.json` | 5404 | `ddaf69808214a44fdd26d3785b66c1367c78277a` |
| `tokenizer/vocab.json` | 2776833 | `4783fe10ac3adce15ac8f358ef5462739852c569` |
| `transformer/config.json` | 541 | `f21592ae2bc9f43052e78785bde7414f219ae369` |
| `vae/config.json` | 821 | `c3f38eb4c188a96a462519159356bd0fcc28cd14` |

### Release controls

Require separate scope dispositions for (1) private experimentation by the project's actual entity, (2) later commercial self-hosting, and (3) supplying weights, runtime images or deployments to others. A research objective alone does not establish eligibility under a noncommercial-use clause. Document which contracts or licences govern each scope, who gave the decision and what terms or notices are required. The current packet seeks no rights decision for production release.

| Boundary | Required evidence before its use |
|---|---|
| Runtime and native components | Exact per-candidate dependency closure in [runtime footprint](RUNTIME_FOOTPRINT.md), including Python, OS/container layers, wheel and native-library licences, codecs, accelerator redistributables and build-only tools. Match the licence/notice bundle to each distributed image or local install. Identify actual files, versions, bytes, hashes, source links and vulnerability disposition. |
| General reuse and deployment | For Apache-2.0 distribution preserve licence, relevant notices, required NOTICE attribution and clear modification notices. Review patent termination, limited trademark grant and no warranty. Determine whether provider image upload, subcontracted processing or vendor redistribution adds obligations. No public mirror or production distribution is within this packet. |
| Data and outputs | No public dataset is planned. Verify volunteer consent, photographer/garment/derivative permissions, approved display and deletion, and whether any implicated design, likeness or evaluator evidence has separate limits. Record model author statements and unresolved training-data questions separately from experiment capture rights. |
| Evidence and approval | Close candidate-level rights with a qualified reviewer and owner sign-off on the exact use, terms and release identifiers. Match immutable source/archive, each reviewed config and weight hash and resolved runtime artifacts. Audit strict offline load, safe formats, no remote code/unexpected destinations and parser absence. Missing provenance or applicable rights conflict blocks only the affected candidate unless a shared boundary is implicated. |

Repository metadata, licence text and small pointer records were inspected during preparation. Exact file-byte verification and all runtime/cleanup checks are future execution gates. The source and licence inventory is incomplete until the listed unresolved items are closed.
