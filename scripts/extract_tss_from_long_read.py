import argparse
from collections import defaultdict
import pandas as pd
import pysam

COMPLEMENT = str.maketrans("ACGTNacgtn", "TGCANtgcan")


def revcomp(seq):
    return seq.translate(COMPLEMENT)[::-1]


def extract_5prime_counts(bam_path, min_mapq=20, max_5p_softclip=20):
    """Extracts 1-based 5' end positions per strand from primary alignments."""
    counts = defaultdict(int)  # (chrom, strand, pos_1based) -> read_count

    with pysam.AlignmentFile(bam_path, "rb") as bam:
        for read in bam.fetch():
            if (
                read.is_unmapped
                or read.is_secondary
                or read.is_supplementary
                or read.mapping_quality < min_mapq
            ):
                continue

            if not read.cigartuples:
                continue

            if not read.is_reverse:
                first_op, first_len = read.cigartuples[0]
                if first_op == 4 and first_len > max_5p_softclip:
                    continue
                tss_1based = read.reference_start + 1
                strand = "+"
            else:
                last_op, last_len = read.cigartuples[-1]
                if last_op == 4 and last_len > max_5p_softclip:
                    continue
                tss_1based = read.reference_end
                strand = "-"

            counts[(read.reference_name, strand, tss_1based)] += 1

    if not counts:
        return pd.DataFrame(columns=["chrom", "strand", "pos", "count"])

    records = [
        {"chrom": c, "strand": s, "pos": p, "count": cnt}
        for (c, s, p), cnt in counts.items()
    ]
    return pd.DataFrame(records).sort_values(["chrom", "strand", "pos"])


def fetch_strand_sequence(fasta, chrom, summit_1based, strand, seq_up, seq_down):
    """
    Fetches 5' -> 3' genomic sequence around summit_1based:
    [summit - seq_up, summit + seq_down] in transcriptional orientation.
    """
    chrom_len = fasta.get_reference_length(chrom)
    if strand == "+":
        start_0 = max(0, (summit_1based - 1) - seq_up)
        end_0 = min(chrom_len, summit_1based + seq_down)
        seq = fasta.fetch(chrom, start_0, end_0).upper()
    else:
        start_0 = max(0, (summit_1based - 1) - seq_down)
        end_0 = min(chrom_len, summit_1based + seq_up)
        seq = revcomp(fasta.fetch(chrom, start_0, end_0).upper())
    return seq


def cluster_and_annotate_tss(
    df, fasta_path, cluster_up=3, cluster_down=12, seq_up=50, seq_down=20, min_reads=5
):
    """Clusters adjacent 5' ends and extracts 5'->3' reference sequence around each TSS."""
    columns = [
        "tss_id",
        "chrom",
        "summit_1based",
        "strand",
        "cluster_start_1based",
        "cluster_end_1based",
        "total_reads",
        "summit_reads",
        "summit_base",
        "seq_window",
        "sequence_5to3",
    ]
    if df.empty:
        return pd.DataFrame(columns=columns)

    peaks = []
    with pysam.FastaFile(fasta_path) as fasta:
        for (chrom, strand), group in df.groupby(["chrom", "strand"]):
            candidates = group.sort_values("count", ascending=False).copy()
            used = set()

            for _, row in candidates.iterrows():
                summit = int(row["pos"])
                if summit in used:
                    continue

                if strand == "+":
                    win_min = summit - cluster_up
                    win_max = summit + cluster_down
                else:
                    win_min = summit - cluster_down
                    win_max = summit + cluster_up

                nearby = group[(group["pos"] >= win_min) & (group["pos"] <= win_max)]
                nearby = nearby[~nearby["pos"].isin(used)]

                total_reads = int(nearby["count"].sum())
                if total_reads >= min_reads:
                    seq = fetch_strand_sequence(
                        fasta, chrom, summit, strand, seq_up, seq_down
                    )
                    summit_base = fetch_strand_sequence(
                        fasta, chrom, summit, strand, 0, 0
                    )
                    peaks.append({
                        "chrom": chrom,
                        "summit_1based": summit,
                        "strand": strand,
                        "cluster_start_1based": int(nearby["pos"].min()),
                        "cluster_end_1based": int(nearby["pos"].max()),
                        "total_reads": total_reads,
                        "summit_reads": int(row["count"]),
                        "summit_base": summit_base,
                        "seq_window": f"-{seq_up}..+{seq_down}",
                        "sequence_5to3": seq,
                    })
                used.update(nearby["pos"].tolist())

    out_df = pd.DataFrame(peaks).sort_values(["chrom", "summit_1based", "strand"]).reset_index(drop=True)
    out_df.insert(0, "tss_id", [f"TSS_{i+1:04d}" for i in range(len(out_df))])
    return out_df


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Extract 5' TSS peaks and sequences from Nanopore BAM")
    parser.add_argument("-b", "--bam", required=True, help="Input sorted & indexed BAM file")
    parser.add_argument("-f", "--fasta", required=True, help="Reference genome FASTA file")
    parser.add_argument("-o", "--out", default="acmnvp_tss.tsv", help="Output TSV filename (default: acmnvp_tss.tsv)")
    parser.add_argument("--min_mapq", type=int, default=20, help="Minimum mapping quality (default: 20)")
    parser.add_argument("--max_softclip", type=int, default=20, help="Max 5' soft-clipped bases allowed (default: 20)")
    parser.add_argument("--cluster_up", type=int, default=3, help="Bases upstream of summit to merge into cluster (default: 3)")
    parser.add_argument("--cluster_down", type=int, default=12, help="Bases downstream of summit to merge into cluster (default: 12)")
    parser.add_argument("--seq_up", type=int, default=50, help="Bases upstream of summit to extract in sequence (default: 50)")
    parser.add_argument("--seq_down", type=int, default=20, help="Bases downstream of summit to extract in sequence (default: 20)")
    parser.add_argument("--min_reads", type=int, default=5, help="Minimum reads per TSS cluster (default: 5)")
    args = parser.parse_args()

    raw_df = extract_5prime_counts(args.bam, args.min_mapq, args.max_softclip)
    tss_df = cluster_and_annotate_tss(
        raw_df,
        fasta_path=args.fasta,
        cluster_up=args.cluster_up,
        cluster_down=args.cluster_down,
        seq_up=args.seq_up,
        seq_down=args.seq_down,
        min_reads=args.min_reads,
    )
    tss_df.to_csv(args.out, sep="\t", index=False)
    print(f"Done: wrote {len(tss_df)} TSS peaks with sequences to {args.out}")